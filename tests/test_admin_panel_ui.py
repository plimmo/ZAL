import unittest
from unittest.mock import MagicMock, patch

import flet as ft

from src.ui.helpers import clear_auth_session, set_auth_session
from src.ui.screens import admin_panel


class AdminPanelUITests(unittest.TestCase):
    def setUp(self):
        set_auth_session("test-token", {"role": "admin"})
        self.page = MagicMock()
        self.view = ft.ListView()
        self.records = {
            "users": [{
                "id": 1,
                "first_name": "Test",
                "last_name": "User",
                "role": "client",
                "email": "user@example.test",
                "phone_number": "+70000000001",
                "is_blocked": False,
            }],
            "trainers": [{
                "id": 2,
                "first_name": "Test",
                "last_name": "Trainer",
                "user_id": None,
                "specialization": None,
                "bio": None,
                "photo_url": None,
                "is_active": True,
            }],
            "classes": [{
                "id": 3,
                "class_name": "Training",
                "instructor_name": "Test Trainer",
                "trainer_id": None,
                "direction_id": None,
                "start_time": "2027-01-01T10:00:00",
                "end_time": "2027-01-01T11:00:00",
                "capacity": 10,
                "room": "A",
                "is_cancelled": False,
            }],
            "memberships": [{
                "id": 4,
                "name": "Monthly",
                "description": None,
                "duration_days": 30,
                "price": 1000,
                "direction_id": None,
                "visit_limit": None,
                "is_active": True,
            }],
            "directions": [{
                "id": 5,
                "name": "Strength",
                "description": None,
                "icon": None,
                "color": None,
                "is_active": True,
            }],
            "promotions": [{
                "id": 6,
                "name": "Discount",
                "description": None,
                "discount_percent": 10,
                "discount_fixed": None,
                "promo_type": "seasonal",
                "valid_from": None,
                "valid_until": None,
                "is_active": True,
            }],
            "competitions": [{
                "id": 7,
                "name": "Competition",
                "description": None,
                "direction_id": None,
                "event_date": "2027-01-01",
                "location": None,
                "is_open": True,
                "is_active": True,
            }],
            "trial": [{
                "id": 8,
                "first_name": "Trial",
                "last_name": "User",
                "phone_number": "+70000000002",
                "status": "PENDING",
                "desired_date": None,
            }],
        }

    def tearDown(self):
        clear_auth_session()

    @patch("src.ui.screens.admin_panel.api_get")
    def test_removal_confirmation_is_available_on_all_manageable_sections(self, api_get):
        api_get.side_effect = lambda url: (self.records[url.rsplit("/", 1)[-1]], None)
        load = admin_panel.build(self.page, self.view)

        for section in admin_panel.DELETE_LABELS:
            with self.subTest(section=section):
                load(section)
                record_card = self.view.controls[-1]
                heading = record_card.content.content.controls[0]
                delete_button = heading.controls[-1]
                self.assertIsInstance(delete_button, ft.IconButton)
                delete_button.on_click(None)
                dialog = self.page.show_dialog.call_args.args[0]
                self.assertIsInstance(dialog, ft.AlertDialog)
                self.assertEqual(len(dialog.actions), 3)
                self.assertTrue(all(
                    isinstance(action, ft.TextButton)
                    for action in dialog.actions
                ))

    @patch("src.ui.screens.admin_panel.api_get")
    def test_user_records_keep_blocking_controls_without_hard_delete(self, api_get):
        api_get.return_value = (self.records["users"], None)
        load = admin_panel.build(self.page, self.view)
        load("users")

        user_card = self.view.controls[-1]
        self.assertFalse(any(
            isinstance(control, ft.IconButton)
            for control in user_card.content.content.controls
        ))

    @patch("src.ui.screens.admin_panel.api_get")
    def test_search_filters_loaded_records_without_refetching(self, api_get):
        users = self.records["users"] + [{
            **self.records["users"][0],
            "id": 9,
            "first_name": "Another",
            "phone_number": "+70000000009",
            "email": "another@example.test",
        }]
        api_get.return_value = (users, None)
        load = admin_panel.build(self.page, self.view)
        load("users")

        search_field = self.view.controls[2]
        self.assertIsInstance(search_field, ft.TextField)
        self.assertEqual(len(self.view.controls), 5)

        search_field.value = "+70000000001"
        search_field.on_change(None)

        self.assertEqual(api_get.call_count, 1)
        self.assertEqual(len(self.view.controls), 4)


if __name__ == "__main__":
    unittest.main()
