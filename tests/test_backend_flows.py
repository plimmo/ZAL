import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["JWT_SECRET_KEY"] = "test-key-for-zal-api-that-is-long-enough"
for _name in (
    "ADMIN_EMAIL",
    "ADMIN_PASSWORD",
    "ADMIN_PHONE_NUMBER",
    "ADMIN_FIRST_NAME",
    "ADMIN_LAST_NAME",
):
    os.environ.pop(_name, None)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from src.backend import bootstrap
from src.backend.database import Base, get_db
from src.backend.models import (
    BookingDB,
    ClassDB,
    CompetitionRegistrationDB,
    DirectionDB,
    LoginChallengeDB,
    MembershipDB,
    UserDB,
    UserMembershipDB,
)
from src.backend.security import hash_password


class BackendFlowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)

        def override_get_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        bootstrap_patcher = patch("main.bootstrap_admin_from_env")
        bootstrap_patcher.start()
        self.addCleanup(bootstrap_patcher.stop)
        self.client = TestClient(app)
        self.client.__enter__()
        self.recovery_codes = {}

        def capture_recovery_email(email, login, code):
            self.recovery_codes[email] = (login, code)

        mailer = patch(
            "src.backend.routers.auth.send_account_recovery_email",
            side_effect=capture_recovery_email,
        )
        mailer.start()
        self.addCleanup(mailer.stop)

    def tearDown(self):
        self.client.__exit__(None, None, None)
        app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def register_client(self, phone="+70000000001", email="client@example.test"):
        response = self.client.post(
            "/auth/register",
            json={
                "first_name": "Test",
                "last_name": "Client",
                "phone_number": phone,
                "email": email,
                "password": "valid-password-123",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertNotIn("access_token", response.json())
        return self.authenticate(email, "valid-password-123")

    def authenticate(self, identifier, password):
        response = self.client.post(
            "/auth/login",
            json={"identifier": identifier, "password": password},
        )
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        return data["user"], {"Authorization": f"Bearer {data['access_token']}"}

    def create_admin(self):
        db = self.session_factory()
        admin = UserDB(
            first_name="Gym",
            last_name="Admin",
            phone_number="+70000000099",
            email="admin@example.test",
            password_hash=hash_password("admin-password-123"),
            role="admin",
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        admin_id = admin.id
        db.close()
        _, headers = self.authenticate("admin@example.test", "admin-password-123")
        return admin_id, headers

    def test_auth_roles_and_goal_progress(self):
        self.assertEqual(self.client.get("/goals").status_code, 401)
        role_spoof = self.client.post(
            "/auth/register",
            json={
                "first_name": "Spoof",
                "last_name": "User",
                "phone_number": "+70000000077",
                "password": "valid-password-123",
                "role": "admin",
            },
        )
        self.assertEqual(role_spoof.status_code, 422)
        user, user_headers = self.register_client()
        self.assertEqual(user["role"], "client")
        self.assertEqual(self.client.get("/auth/me", headers=user_headers).json()["id"], user["id"])
        self.assertEqual(self.client.get("/trial", headers=user_headers).status_code, 403)

        created = self.client.post(
            "/goals",
            headers=user_headers,
            json={
                "title": "Жим лёжа",
                "exercise": "Жим лёжа",
                "target_value": 100,
                "unit": "кг",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        goal_id = created.json()["id"]

        updated = self.client.patch(
            f"/goals/{goal_id}",
            headers=user_headers,
            json={"target_value": 120},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["target_value"], 120)

        progress = self.client.post(
            f"/goals/{goal_id}/progress",
            headers=user_headers,
            json={"value": 120, "note": "Первый максимум"},
        )
        self.assertEqual(progress.status_code, 201, progress.text)
        goal = self.client.get("/goals", headers=user_headers).json()[0]
        self.assertEqual(goal["status"], "COMPLETED")
        self.assertEqual(goal["current_value"], 120)

        other_user, other_headers = self.register_client(
            phone="+70000000002",
            email="other@example.test",
        )
        self.assertNotEqual(other_user["id"], user["id"])
        self.assertEqual(
            self.client.get(f"/goals/{goal_id}/progress", headers=other_headers).status_code,
            404,
        )

        _, admin_headers = self.create_admin()
        self.assertEqual(self.client.get("/trial", headers=admin_headers).status_code, 200)

    def test_registration_allows_missing_or_blank_phone(self):
        for index, phone in enumerate((None, ""), start=1):
            email = f"no-phone-{index}@example.test"
            payload = {
                "first_name": "Test",
                "last_name": "Client",
                "email": email,
                "password": "valid-password-123",
            }
            if phone is not None:
                payload["phone_number"] = phone

            registered = self.client.post("/auth/register", json=payload)
            self.assertEqual(registered.status_code, 201, registered.text)
            self.assertNotIn("access_token", registered.json())

            user, headers = self.authenticate(email, payload["password"])
            self.assertIsNone(user["phone_number"])
            self.assertEqual(
                self.client.get("/auth/me", headers=headers).json()["phone_number"],
                None,
            )

            recovery = self.client.post(
                "/auth/recovery/request",
                json={"email": email},
            )
            self.assertEqual(recovery.status_code, 200, recovery.text)
            self.assertEqual(self.recovery_codes[email][0], email)

        invalid_phone = self.client.post(
            "/auth/register",
            json={
                "first_name": "Test",
                "last_name": "Client",
                "phone_number": "123",
                "email": "invalid-phone@example.test",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(invalid_phone.status_code, 422)

    def test_visit_quota_is_counted_on_staff_checkin_and_renewal_extends(self):
        user, user_headers = self.register_client()
        admin_id, admin_headers = self.create_admin()

        db = self.session_factory()
        direction = DirectionDB(name="Пауэрлифтинг")
        db.add(direction)
        db.flush()
        membership = MembershipDB(
            name="Вводный курс",
            duration_days=30,
            price=1000,
            direction_id=direction.id,
            visit_limit=2,
            is_active=True,
        )
        db.add(membership)
        db.flush()

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        classes = [
            ClassDB(
                class_name=f"Тренировка {index}",
                instructor_name="Тренер",
                direction_id=direction.id,
                start_time=now + timedelta(days=index + 1),
                end_time=now + timedelta(days=index + 1, hours=1),
                schedule=now + timedelta(days=index + 1),
                capacity=10,
                room="Зал A",
            )
            for index in range(3)
        ]
        db.add_all(classes)
        db.commit()
        membership_id = membership.id
        class_ids = [gym_class.id for gym_class in classes]
        db.close()

        topup = self.client.post(
            f"/admin/users/{user['id']}/balance/topup",
            headers=admin_headers,
            json={"amount": 5000},
        )
        self.assertEqual(topup.status_code, 200, topup.text)
        denied_topup = self.client.post(
            f"/admin/users/{user['id']}/balance/topup",
            headers=user_headers,
            json={"amount": 100},
        )
        self.assertEqual(denied_topup.status_code, 403)
        purchase = self.client.post(
            "/purchase",
            headers=user_headers,
            json={"membership_id": membership_id},
        )
        self.assertEqual(purchase.status_code, 200, purchase.text)
        self.assertEqual(purchase.json()["visit_limit"], 2)

        for class_id in class_ids[:2]:
            booking = self.client.post(
                "/bookings",
                headers=user_headers,
                json={"class_id": class_id},
            )
            self.assertEqual(booking.status_code, 200, booking.text)
            checkin = self.client.post(
                "/attendance/checkin",
                headers=admin_headers,
                json={"user_id": user["id"], "class_id": class_id},
            )
            self.assertEqual(checkin.status_code, 200, checkin.text)

        profile = self.client.get("/users/me/profile", headers=user_headers).json()
        active = profile["active_memberships"][0]
        self.assertEqual(active["visits_used"], 2)
        self.assertEqual(active["visits_remaining"], 0)
        self.assertEqual(profile["attended_count"], 2)

        denied_booking = self.client.post(
            "/bookings",
            headers=user_headers,
            json={"class_id": class_ids[2]},
        )
        self.assertEqual(denied_booking.status_code, 403)

        renewal = self.client.post(
            "/purchase",
            headers=user_headers,
            json={"membership_id": membership_id},
        )
        self.assertEqual(renewal.status_code, 200, renewal.text)
        self.assertEqual(renewal.json()["visit_limit"], 4)
        self.assertEqual(renewal.json()["message"], "Абонемент продлён")
        renewed_profile = self.client.get("/users/me/profile", headers=user_headers).json()
        self.assertEqual(renewed_profile["active_memberships"][0]["visits_remaining"], 2)

        subscription_id = active["user_membership_id"]
        cancellation = self.client.delete(
            f"/memberships/{subscription_id}",
            headers=user_headers,
        )
        self.assertEqual(cancellation.status_code, 200, cancellation.text)
        self.assertGreater(cancellation.json()["refunded"], 0)
        self.assertLessEqual(cancellation.json()["refunded"], 2000)
        self.assertEqual(cancellation.json()["cancelled_bookings"], 2)

    def test_placeholder_seed_password_is_rejected_as_invalid_credentials(self):
        db = self.session_factory()
        db.add(UserDB(
            first_name="Seed",
            last_name="Account",
            phone_number="+70000000098",
            email="seed@example.test",
            password_hash="hashed123456789",
            role="client",
        ))
        db.commit()
        db.close()

        response = self.client.post(
            "/auth/login",
            json={"identifier": "seed@example.test", "password": "any-password"},
        )
        self.assertEqual(response.status_code, 401)

    def test_login_does_not_require_email_code(self):
        response = self.client.post(
            "/auth/register",
            json={
                "first_name": "Two",
                "last_name": "Factor",
                "phone_number": "+70000000096",
                "email": "2fa@example.test",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)

        login = self.client.post(
            "/auth/login",
            json={"identifier": "2fa@example.test", "password": "valid-password-123"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        self.assertIn("access_token", login.json())
        self.assertNotIn("2fa@example.test", self.recovery_codes)
        self.assertFalse(login.json()["user"]["email_verified"])

    def test_phone_login_accepts_country_code_and_format_variations(self):
        registration = self.client.post(
            "/auth/register",
            json={
                "first_name": "Phone",
                "last_name": "User",
                "phone_number": "8 (900) 000-00-11",
                "email": "phone@example.test",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(registration.status_code, 201, registration.text)

        db = self.session_factory()
        user = db.query(UserDB).filter(UserDB.email == "phone@example.test").first()
        user_id = user.id
        self.assertEqual(user.phone_number, "+79000000011")
        db.close()

        for phone in ("+7 900-000-00-11", "9000000011", "89000000011"):
            with self.subTest(phone_format=phone):
                login = self.client.post(
                    "/auth/login",
                    json={"identifier": phone, "password": "valid-password-123"},
                )
                self.assertEqual(login.status_code, 200, login.text)
                self.assertEqual(login.json()["user"]["id"], user_id)

        duplicate = self.client.post(
            "/auth/register",
            json={
                "first_name": "Duplicate",
                "last_name": "Phone",
                "phone_number": "+7 900 000 00 11",
                "email": "duplicate-phone@example.test",
                "password": "valid-password-456",
            },
        )
        self.assertEqual(duplicate.status_code, 409)

        db = self.session_factory()
        user = db.query(UserDB).filter(UserDB.id == user_id).first()
        user.phone_number = "8 (900) 000-00-11"
        db.commit()
        db.close()
        legacy_login = self.client.post(
            "/auth/login",
            json={
                "identifier": "+7 900 000 00 11",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(legacy_login.status_code, 200, legacy_login.text)
        self.assertEqual(legacy_login.json()["user"]["id"], user_id)

    def test_recovery_is_generic_and_resets_password_with_one_time_code(self):
        registration = self.client.post(
            "/auth/register",
            json={
                "first_name": "Recovery",
                "last_name": "User",
                "phone_number": "+70000000095",
                "email": "recovery@example.test",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(registration.status_code, 201, registration.text)

        unknown = self.client.post(
            "/auth/recovery/request",
            json={"email": "missing@example.test"},
        )
        sent = self.client.post(
            "/auth/recovery/request",
            json={"email": "RECOVERY@example.test"},
        )
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(sent.status_code, 200, sent.text)
        self.assertEqual(unknown.json()["message"], sent.json()["message"])
        self.assertEqual(
            self.recovery_codes["recovery@example.test"][0],
            "+70000000095",
        )
        original_recovery = self.recovery_codes["recovery@example.test"]

        resent = self.client.post(
            "/auth/recovery/request",
            json={"email": "recovery@example.test"},
        )
        self.assertEqual(resent.json()["challenge_id"], sent.json()["challenge_id"])
        self.assertEqual(self.recovery_codes["recovery@example.test"], original_recovery)

        login, code = self.recovery_codes["recovery@example.test"]
        wrong_code = "000000" if code != "000000" else "000001"
        rejected = self.client.post(
            "/auth/recovery/confirm",
            json={
                "challenge_id": sent.json()["challenge_id"],
                "code": wrong_code,
                "new_password": "updated-password-456",
            },
        )
        self.assertEqual(rejected.status_code, 401)

        reset = self.client.post(
            "/auth/recovery/confirm",
            json={
                "challenge_id": sent.json()["challenge_id"],
                "code": code,
                "new_password": "updated-password-456",
            },
        )
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertEqual(reset.json()["login"], login)
        old_password = self.client.post(
            "/auth/login",
            json={"identifier": login, "password": "valid-password-123"},
        )
        self.assertEqual(old_password.status_code, 401)
        new_password = self.client.post(
            "/auth/login",
            json={"identifier": login, "password": "updated-password-456"},
        )
        self.assertEqual(new_password.status_code, 200, new_password.text)

        reused = self.client.post(
            "/auth/recovery/confirm",
            json={
                "challenge_id": sent.json()["challenge_id"],
                "code": code,
                "new_password": "another-password-789",
            },
        )
        self.assertEqual(reused.status_code, 400)

    def test_recovery_code_expires_and_locks_after_five_attempts(self):
        self.client.post(
            "/auth/register",
            json={
                "first_name": "Recovery",
                "last_name": "Limit",
                "phone_number": "+70000000094",
                "email": "limit@example.test",
                "password": "valid-password-123",
            },
        )
        requested = self.client.post(
            "/auth/recovery/request",
            json={"email": "limit@example.test"},
        )
        code = self.recovery_codes["limit@example.test"][1]
        wrong_code = "000000" if code != "000000" else "000001"
        for _ in range(5):
            rejected = self.client.post(
                "/auth/recovery/confirm",
                json={
                    "challenge_id": requested.json()["challenge_id"],
                    "code": wrong_code,
                    "new_password": "updated-password-456",
                },
            )
            self.assertEqual(rejected.status_code, 401)
        exhausted = self.client.post(
            "/auth/recovery/confirm",
            json={
                "challenge_id": requested.json()["challenge_id"],
                "code": code,
                "new_password": "updated-password-456",
            },
        )
        self.assertEqual(exhausted.status_code, 400)

        self.client.post(
            "/auth/register",
            json={
                "first_name": "Recovery",
                "last_name": "Expired",
                "phone_number": "+70000000092",
                "email": "expired@example.test",
                "password": "valid-password-123",
            },
        )
        expiring = self.client.post(
            "/auth/recovery/request",
            json={"email": "expired@example.test"},
        )
        expired_code = self.recovery_codes["expired@example.test"][1]
        db = self.session_factory()
        db.query(LoginChallengeDB).filter(
            LoginChallengeDB.id == expiring.json()["challenge_id"],
        ).update(
            {"expires_at": datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)},
            synchronize_session=False,
        )
        db.commit()
        db.close()
        expired = self.client.post(
            "/auth/recovery/confirm",
            json={
                "challenge_id": expiring.json()["challenge_id"],
                "code": expired_code,
                "new_password": "updated-password-456",
            },
        )
        self.assertEqual(expired.status_code, 400)

    def test_recovery_reports_smtp_configuration_failure(self):
        self.client.post(
            "/auth/register",
            json={
                "first_name": "Mail",
                "last_name": "Failure",
                "phone_number": "+70000000093",
                "email": "mail-failure@example.test",
                "password": "valid-password-123",
            },
        )
        with self.assertLogs("src.backend.routers.auth", level="ERROR"):
            with patch(
                "src.backend.routers.auth.send_account_recovery_email",
                side_effect=RuntimeError("SMTP is not configured"),
            ):
                response = self.client.post(
                    "/auth/recovery/request",
                    json={"email": "mail-failure@example.test"},
                )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "SMTP is not configured")

    def test_admin_can_block_user_and_manage_records(self):
        user, user_headers = self.register_client()
        admin_id, admin_headers = self.create_admin()

        review_submission = self.client.post(
            "/reviews",
            headers=user_headers,
            json={"text": "Отзыв для удаления", "rating": 5},
        )
        self.assertEqual(review_submission.status_code, 200, review_submission.text)
        pending_reviews = self.client.get("/admin/reviews", headers=admin_headers)
        self.assertEqual(pending_reviews.status_code, 200, pending_reviews.text)
        review_id = pending_reviews.json()[0]["id"]
        forbidden_review_delete = self.client.delete(
            f"/admin/reviews/{review_id}",
            headers=user_headers,
        )
        self.assertEqual(forbidden_review_delete.status_code, 403)
        deleted_review = self.client.delete(
            f"/admin/reviews/{review_id}",
            headers=admin_headers,
        )
        self.assertEqual(deleted_review.status_code, 200, deleted_review.text)
        self.assertNotIn(
            review_id,
            [
                review["id"]
                for review in self.client.get("/admin/reviews", headers=admin_headers).json()
            ],
        )

        self.assertEqual(self.client.get("/admin/users", headers=user_headers).status_code, 403)
        self.assertEqual(
            self.client.patch(
                f"/admin/users/{admin_id}/block",
                headers=admin_headers,
                json={"blocked": True},
            ).status_code,
            403,
        )

        blocked = self.client.patch(
            f"/admin/users/{user['id']}/block",
            headers=admin_headers,
            json={"blocked": True, "reason": "Проверка"},
        )
        self.assertEqual(blocked.status_code, 200, blocked.text)
        self.assertEqual(
            self.client.get("/auth/me", headers=user_headers).status_code,
            403,
        )
        blocked_checkin = self.client.post(
            "/attendance/checkin",
            headers=admin_headers,
            json={"user_id": user["id"]},
        )
        self.assertEqual(blocked_checkin.status_code, 403)
        blocked_login = self.client.post(
            "/auth/login",
            json={
                "identifier": "client@example.test",
                "password": "valid-password-123",
            },
        )
        self.assertEqual(blocked_login.status_code, 403)

        direction = self.client.post(
            "/admin/directions",
            headers=admin_headers,
            json={"name": "Кроссфит", "color": "#ffcc00"},
        )
        self.assertEqual(direction.status_code, 201, direction.text)
        archived = self.client.patch(
            f"/admin/directions/{direction.json()['id']}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(archived.status_code, 200, archived.text)
        public_directions = self.client.get("/directions").json()
        self.assertNotIn(direction.json()["id"], [item["id"] for item in public_directions])

        unblocked = self.client.patch(
            f"/admin/users/{user['id']}/block",
            headers=admin_headers,
            json={"blocked": False},
        )
        self.assertEqual(unblocked.status_code, 200, unblocked.text)

        direction = self.client.post(
            "/admin/directions",
            headers=admin_headers,
            json={"name": "Пауэрлифтинг"},
        ).json()
        trainer_response = self.client.post(
            "/admin/trainers",
            headers=admin_headers,
            json={
                "first_name": "Тест",
                "last_name": "Тренер",
                "specialization": "Силовые",
                "user_id": user["id"],
            },
        )
        self.assertEqual(trainer_response.status_code, 201, trainer_response.text)
        trainer = trainer_response.json()
        self.assertEqual(
            self.client.get("/auth/me", headers=user_headers).json()["role"],
            "trainer",
        )

        start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(
            tzinfo=None, minute=0, second=0, microsecond=0,
        )
        class_response = self.client.post(
            "/admin/classes",
            headers=admin_headers,
            json={
                "class_name": "Силовая тренировка",
                "trainer_id": trainer["id"],
                "direction_id": direction["id"],
                "start_time": start.isoformat(),
                "end_time": (start + timedelta(hours=1)).isoformat(),
                "capacity": 12,
                "room": "Зал A",
            },
        )
        self.assertEqual(class_response.status_code, 201, class_response.text)
        class_id = class_response.json()["id"]
        updated_class = self.client.patch(
            f"/admin/classes/{class_id}",
            headers=admin_headers,
            json={"capacity": 14},
        )
        self.assertEqual(updated_class.status_code, 200, updated_class.text)
        self.assertEqual(updated_class.json()["capacity"], 14)

        membership = self.client.post(
            "/admin/memberships",
            headers=admin_headers,
            json={
                "name": "Силовой",
                "duration_days": 30,
                "price": 2500,
                "direction_id": direction["id"],
                "visit_limit": 8,
            },
        )
        self.assertEqual(membership.status_code, 201, membership.text)
        self.assertEqual(
            self.client.get("/admin/memberships", headers=admin_headers).status_code,
            200,
        )
        archived_membership = self.client.patch(
            f"/admin/memberships/{membership.json()['id']}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(archived_membership.status_code, 200, archived_membership.text)
        self.assertNotIn(
            membership.json()["id"],
            [row["id"] for row in self.client.get("/memberships").json()],
        )

        promotion = self.client.post(
            "/admin/promotions",
            headers=admin_headers,
            json={
                "name": "Проверка скидки",
                "promo_type": "seasonal",
                "discount_percent": 10,
                "valid_from": "2026-12-01",
                "valid_until": "2027-01-31",
            },
        )
        self.assertEqual(promotion.status_code, 201, promotion.text)
        public_promotions = self.client.get("/promotions")
        self.assertEqual(public_promotions.status_code, 200, public_promotions.text)
        public_promotion = next(
            item
            for item in public_promotions.json()
            if item["id"] == promotion.json()["id"]
        )
        self.assertEqual(public_promotion["valid_from"], "2026-12-01")
        self.assertEqual(public_promotion["valid_until"], "2027-01-31")
        closed_promotion = self.client.patch(
            f"/admin/promotions/{promotion.json()['id']}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(closed_promotion.status_code, 200, closed_promotion.text)
        self.assertNotIn(
            promotion.json()["id"],
            [row["id"] for row in self.client.get("/promotions").json()],
        )

        deletable_promotion = self.client.post(
            "/admin/promotions",
            headers=admin_headers,
            json={
                "name": "Удаляемая акция",
                "promo_type": "seasonal",
                "discount_fixed": 250,
            },
        )
        self.assertEqual(deletable_promotion.status_code, 201, deletable_promotion.text)
        purchase_record = UserMembershipDB(
            user_id=user["id"],
            membership_id=membership.json()["id"],
            start_date=datetime.now().date(),
            end_date=datetime.now(),
            promo_id=deletable_promotion.json()["id"],
            price_paid=2250,
        )
        db = self.session_factory()
        db.add(purchase_record)
        db.commit()
        purchase_id = purchase_record.id
        db.close()
        membership_delete_after_purchase = self.client.delete(
            f"/admin/memberships/{membership.json()['id']}",
            headers=admin_headers,
        )
        self.assertEqual(membership_delete_after_purchase.status_code, 409)
        forbidden_delete = self.client.delete(
            f"/admin/promotions/{deletable_promotion.json()['id']}",
            headers=user_headers,
        )
        self.assertEqual(forbidden_delete.status_code, 403)
        deleted = self.client.delete(
            f"/admin/promotions/{deletable_promotion.json()['id']}",
            headers=admin_headers,
        )
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(deleted.json()["message"], "Акция удалена")
        db = self.session_factory()
        preserved_purchase = db.query(UserMembershipDB).filter(
            UserMembershipDB.id == purchase_id,
        ).first()
        self.assertIsNotNone(preserved_purchase)
        self.assertIsNone(preserved_purchase.promo_id)
        self.assertEqual(float(preserved_purchase.price_paid), 2250)
        db.close()
        direction_delete_blocked = self.client.delete(
            f"/admin/directions/{direction['id']}",
            headers=admin_headers,
        )
        self.assertEqual(direction_delete_blocked.status_code, 409)

        competition = self.client.post(
            "/admin/competitions",
            headers=admin_headers,
            json={
                "name": "Соревнование",
                "event_date": "2027-01-15",
                "direction_id": direction["id"],
                "location": "Зал A",
            },
        )
        self.assertEqual(competition.status_code, 201, competition.text)
        closed_competition = self.client.patch(
            f"/admin/competitions/{competition.json()['id']}",
            headers=admin_headers,
            json={"is_open": False},
        )
        self.assertEqual(closed_competition.status_code, 200, closed_competition.text)
        self.assertIn("is_open", closed_competition.json(), closed_competition.text)
        self.assertFalse(closed_competition.json()["is_open"])
        archived_competition = self.client.patch(
            f"/admin/competitions/{competition.json()['id']}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(archived_competition.status_code, 200, archived_competition.text)
        self.assertFalse(archived_competition.json()["is_active"])
        self.assertNotIn(
            competition.json()["id"],
            [row["id"] for row in self.client.get("/competitions").json()],
        )
        archived_registration = self.client.post(
            "/competitions/register",
            headers=user_headers,
            json={"competition_id": competition.json()["id"]},
        )
        self.assertEqual(archived_registration.status_code, 404)
        restored_competition = self.client.patch(
            f"/admin/competitions/{competition.json()['id']}",
            headers=admin_headers,
            json={"is_active": True},
        )
        self.assertEqual(restored_competition.status_code, 200, restored_competition.text)
        self.assertIn(
            competition.json()["id"],
            [row["id"] for row in self.client.get("/competitions").json()],
        )
        db = self.session_factory()
        db.add(CompetitionRegistrationDB(
            competition_id=competition.json()["id"],
            user_id=user["id"],
        ))
        db.commit()
        db.close()
        registered_competition_delete = self.client.delete(
            f"/admin/competitions/{competition.json()['id']}",
            headers=admin_headers,
        )
        self.assertEqual(registered_competition_delete.status_code, 409)

        trial = self.client.post(
            "/trial",
            json={
                "first_name": "Новый",
                "last_name": "Клиент",
                "phone_number": "+70000000095",
                "email": "trial@example.test",
            },
        )
        self.assertEqual(trial.status_code, 200, trial.text)
        trials = self.client.get("/admin/trial", headers=admin_headers)
        self.assertEqual(trials.status_code, 200, trials.text)
        trial_id = trials.json()[0]["id"]
        updated_trial = self.client.patch(
            f"/admin/trial/{trial_id}",
            headers=admin_headers,
            json={"status": "CONFIRMED"},
        )
        self.assertEqual(updated_trial.status_code, 200, updated_trial.text)
        self.assertEqual(updated_trial.json()["status"], "CONFIRMED")
        deleted_trial = self.client.delete(
            f"/admin/trial/{trial_id}",
            headers=admin_headers,
        )
        self.assertEqual(deleted_trial.status_code, 200, deleted_trial.text)
        self.assertNotIn(
            trial_id,
            [
                request["id"]
                for request in self.client.get("/admin/trial", headers=admin_headers).json()
            ],
        )

        db = self.session_factory()
        db.add(BookingDB(user_id=user["id"], class_id=class_id))
        db.commit()
        db.close()
        class_delete_blocked = self.client.delete(
            f"/admin/classes/{class_id}",
            headers=admin_headers,
        )
        self.assertEqual(class_delete_blocked.status_code, 409)
        db = self.session_factory()
        db.query(BookingDB).filter(BookingDB.class_id == class_id).delete()
        db.commit()
        db.close()

        cancelled = self.client.patch(
            f"/admin/classes/{class_id}",
            headers=admin_headers,
            json={"is_cancelled": True},
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertNotIn(
            class_id,
            [row["id"] for row in self.client.get("/classes").json()],
        )

        fired = self.client.patch(
            f"/admin/trainers/{trainer['id']}",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(fired.status_code, 200, fired.text)
        self.assertEqual(
            self.client.get("/auth/me", headers=user_headers).json()["role"],
            "client",
        )
        deleted_trainer = self.client.delete(
            f"/admin/trainers/{trainer['id']}",
            headers=admin_headers,
        )
        self.assertEqual(deleted_trainer.status_code, 200, deleted_trainer.text)
        class_after_trainer_delete = self.client.get("/admin/classes", headers=admin_headers)
        self.assertEqual(class_after_trainer_delete.status_code, 200)
        saved_class = next(
            item for item in class_after_trainer_delete.json() if item["id"] == class_id
        )
        self.assertIsNone(saved_class["trainer_id"])
        deleted_class = self.client.delete(
            f"/admin/classes/{class_id}",
            headers=admin_headers,
        )
        self.assertEqual(deleted_class.status_code, 200, deleted_class.text)
        forbidden_role = self.client.patch(
            f"/admin/users/{user['id']}/role",
            headers=admin_headers,
            json={"role": "admin"},
        )
        self.assertEqual(forbidden_role.status_code, 422)

    def test_environment_bootstrap_creates_admin_idempotently(self):
        config = {
            "ADMIN_EMAIL": "bootstrapped@example.test",
            "ADMIN_PASSWORD": "bootstrap-password-123",
            "ADMIN_PHONE_NUMBER": "+70000000097",
            "ADMIN_FIRST_NAME": "Bootstrap",
            "ADMIN_LAST_NAME": "Admin",
        }
        with patch.object(bootstrap, "SessionLocal", self.session_factory):
            with patch.dict(os.environ, config):
                bootstrap.bootstrap_admin_from_env()
                bootstrap.bootstrap_admin_from_env()

        user, _ = self.authenticate("bootstrapped@example.test", "bootstrap-password-123")
        self.assertEqual(user["role"], "admin")

    def test_support_conversations_are_private_and_admin_managed(self):
        user, user_headers = self.register_client()
        _, admin_headers = self.create_admin()
        self.assertEqual(
            self.client.post(
                "/support/conversations",
                json={"subject": "Тема", "message": "Первое сообщение"},
            ).status_code,
            401,
        )

        created = self.client.post(
            "/support/conversations",
            headers=user_headers,
            json={
                "subject": "  Вопрос по абонементу  ",
                "message": "  Подскажите, пожалуйста  ",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        conversation = created.json()
        self.assertEqual(conversation["subject"], "Вопрос по абонементу")
        self.assertEqual(conversation["status"], "OPEN")
        admin_notifications = self.client.get(
            "/users/me/notifications",
            headers=admin_headers,
        )
        self.assertEqual(admin_notifications.status_code, 200)
        self.assertEqual(
            admin_notifications.json()[0]["type"],
            "support_message",
        )

        own_messages = self.client.get(
            f"/support/conversations/{conversation['id']}/messages",
            headers=user_headers,
        )
        self.assertEqual(own_messages.status_code, 200, own_messages.text)
        self.assertEqual(own_messages.json()[0]["body"], "Подскажите, пожалуйста")

        _, other_headers = self.register_client(
            phone="+70000000002",
            email="other-support@example.test",
        )
        self.assertEqual(
            self.client.get(
                f"/support/conversations/{conversation['id']}/messages",
                headers=other_headers,
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                "/admin/support/conversations",
                headers=user_headers,
            ).status_code,
            403,
        )

        inbox = self.client.get(
            "/admin/support/conversations",
            headers=admin_headers,
        )
        self.assertEqual(inbox.status_code, 200, inbox.text)
        self.assertEqual(inbox.json()[0]["requester_name"], "Test Client")
        self.assertEqual(
            self.client.get(
                "/support/conversations",
                headers=admin_headers,
            ).status_code,
            403,
        )

        admin_reply = self.client.post(
            f"/admin/support/conversations/{conversation['id']}/messages",
            headers=admin_headers,
            json={"body": "Ответ администрации"},
        )
        self.assertEqual(admin_reply.status_code, 201, admin_reply.text)
        user_notifications = self.client.get(
            "/users/me/notifications",
            headers=user_headers,
        )
        self.assertEqual(user_notifications.status_code, 200)
        self.assertEqual(
            user_notifications.json()[0]["message"],
            "Ответ администрации по обращению «Вопрос по абонементу».",
        )
        messages = self.client.get(
            f"/support/conversations/{conversation['id']}/messages",
            headers=user_headers,
        )
        self.assertEqual(
            [message["sender_role"] for message in messages.json()],
            ["client", "admin"],
        )

        closed = self.client.patch(
            f"/admin/support/conversations/{conversation['id']}",
            headers=admin_headers,
            json={"status": "CLOSED"},
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(
            self.client.post(
                f"/support/conversations/{conversation['id']}/messages",
                headers=user_headers,
                json={"body": "Ещё вопрос"},
            ).status_code,
            409,
        )
        reopened = self.client.patch(
            f"/admin/support/conversations/{conversation['id']}",
            headers=admin_headers,
            json={"status": "OPEN"},
        )
        self.assertEqual(reopened.status_code, 200, reopened.text)
        self.assertEqual(
            self.client.post(
                f"/support/conversations/{conversation['id']}/messages",
                headers=user_headers,
                json={"body": "Спасибо"},
            ).status_code,
            201,
        )
        admin_notifications = self.client.get(
            "/users/me/notifications",
            headers=admin_headers,
        )
        self.assertEqual(
            len(admin_notifications.json()),
            2,
        )

    def test_support_attachments_are_limited_and_only_available_to_participants(self):
        _, user_headers = self.register_client()
        _, other_headers = self.register_client(
            phone="+70000000002",
            email="other-attachment@example.test",
        )
        _, admin_headers = self.create_admin()
        conversation_response = self.client.post(
            "/support/conversations",
            headers=user_headers,
            json={"subject": "Файлы", "message": "Первое сообщение"},
        )
        self.assertEqual(conversation_response.status_code, 201)
        conversation_id = conversation_response.json()["id"]

        with tempfile.TemporaryDirectory() as upload_dir:
            with patch(
                "src.backend.routers.support.SUPPORT_UPLOAD_DIR",
                Path(upload_dir),
            ):
                user_upload = self.client.post(
                    f"/support/conversations/{conversation_id}/messages/attachments",
                    headers=user_headers,
                    data={"body": "Фото с тренировки"},
                    files=[
                        ("files", ("progress.jpg", b"image-data", "image/jpeg")),
                    ],
                )
                self.assertEqual(user_upload.status_code, 201, user_upload.text)
                user_message = user_upload.json()
                self.assertEqual(
                    user_message["attachments"][0]["filename"],
                    "progress.jpg",
                )

                download_url = user_message["attachments"][0]["download_url"]
                self.assertEqual(
                    self.client.get(download_url, headers=user_headers).content,
                    b"image-data",
                )
                self.assertEqual(
                    self.client.get(download_url, headers=admin_headers).content,
                    b"image-data",
                )
                self.assertEqual(
                    self.client.get(
                        download_url,
                        headers=other_headers,
                    ).status_code,
                    404,
                )
                self.assertEqual(
                    self.client.get(download_url).status_code,
                    401,
                )

                admin_upload = self.client.post(
                    f"/admin/support/conversations/{conversation_id}/messages/attachments",
                    headers=admin_headers,
                    files=[
                        ("files", ("reply.pdf", b"pdf-data", "application/pdf")),
                    ],
                )
                self.assertEqual(admin_upload.status_code, 201, admin_upload.text)
                self.assertEqual(admin_upload.json()["body"], "")
                self.assertEqual(
                    admin_upload.json()["attachments"][0]["filename"],
                    "reply.pdf",
                )
                audio_upload = self.client.post(
                    f"/admin/support/conversations/{conversation_id}/messages/attachments",
                    headers=admin_headers,
                    files=[
                        ("files", ("warmup.mp3", b"audio-data", "audio/mpeg")),
                    ],
                )
                self.assertEqual(audio_upload.status_code, 201, audio_upload.text)
                self.assertEqual(
                    audio_upload.json()["attachments"][0]["content_type"],
                    "audio/mpeg",
                )

                with patch(
                    "src.backend.routers.support.MAX_ATTACHMENT_BYTES",
                    4,
                ):
                    oversized = self.client.post(
                        f"/support/conversations/{conversation_id}/messages/attachments",
                        headers=user_headers,
                        files=[
                            ("files", ("large.txt", b"12345", "text/plain")),
                        ],
                    )
                self.assertEqual(oversized.status_code, 413, oversized.text)
                unsupported = self.client.post(
                    f"/support/conversations/{conversation_id}/messages/attachments",
                    headers=user_headers,
                    files=[
                        ("files", ("program.exe", b"binary", "application/octet-stream")),
                    ],
                )
                self.assertEqual(unsupported.status_code, 415, unsupported.text)
                self.assertEqual(
                    len(list(Path(upload_dir).iterdir())),
                    3,
                )

    def test_environment_bootstrap_skips_when_admin_settings_are_empty(self):
        config = {
            "ADMIN_EMAIL": "",
            "ADMIN_PASSWORD": "",
            "ADMIN_PHONE_NUMBER": "",
            "ADMIN_FIRST_NAME": "",
            "ADMIN_LAST_NAME": "",
        }
        with patch.dict(os.environ, config):
            bootstrap.bootstrap_admin_from_env()


if __name__ == "__main__":
    unittest.main()
