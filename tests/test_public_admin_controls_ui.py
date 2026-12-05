import unittest
from unittest.mock import MagicMock, patch

import flet as ft

from src.ui.helpers import clear_auth_session, set_auth_session
from src.ui.screens import (
    competitions,
    directions,
    memberships,
    promotions,
    reviews,
    schedule,
    trainers,
)


class PublicAdminControlsUITests(unittest.TestCase):
    def setUp(self):
        set_auth_session("test-token", {"role": "admin"})
        self.page = MagicMock()
        self.cases = [
            (
                memberships,
                [{
                    "id": 1,
                    "name": "Абонемент",
                    "description": "",
                    "duration_days": 30,
                    "price": 1000,
                }, {
                    "id": 11,
                    "name": "Студенческий тариф",
                    "description": "Для студентов",
                    "duration_days": 14,
                    "price": 500,
                }],
                2,
            ),
            (
                schedule,
                [{
                    "id": 2,
                    "class_name": "Тренировка",
                    "start_time": "2027-01-01T10:00:00",
                    "end_time": "2027-01-01T11:00:00",
                    "room": "Зал A",
                    "instructor_name": "Тренер",
                    "capacity": 10,
                }, {
                    "id": 12,
                    "class_name": "Йога",
                    "start_time": "2027-01-02T10:00:00",
                    "end_time": "2027-01-02T11:00:00",
                    "room": "Зал B",
                    "instructor_name": "Инструктор",
                    "capacity": 12,
                }],
                2,
            ),
            (
                trainers,
                [{
                    "id": 3,
                    "first_name": "Тест",
                    "last_name": "Тренер",
                    "specialization": "",
                    "bio": "",
                }, {
                    "id": 13,
                    "first_name": "Анна",
                    "last_name": "Другова",
                    "specialization": "Йога",
                    "bio": "Другой тренер",
                }],
                2,
            ),
            (
                directions,
                [
                    {"id": 4, "name": "Бокс", "description": "Техника ударов"},
                    {"id": 14, "name": "Йога", "description": "Гибкость и баланс"},
                ],
                2,
            ),
            (
                promotions,
                [
                    {
                        "id": 15,
                        "name": "Летняя акция",
                        "description": "Скидка на абонемент",
                        "discount_percent": 10,
                        "discount_fixed": None,
                    },
                    {
                        "id": 16,
                        "name": "Пробное занятие",
                        "description": "Первое посещение",
                        "discount_percent": None,
                        "discount_fixed": 300,
                    },
                ],
                2,
            ),
            (
                competitions,
                [{
                    "id": 5,
                    "name": "Соревнование",
                    "event_date": "2027-01-01",
                    "location": "",
                    "description": "",
                    "is_open": False,
                }, {
                    "id": 16,
                    "name": "Турнир",
                    "event_date": "2027-02-01",
                    "location": "Другой зал",
                    "description": "Описание турнира",
                    "is_open": False,
                }],
                2,
            ),
            (
                reviews,
                [{
                    "id": 6,
                    "author_name": "Пользователь",
                    "rating": 5,
                    "text": "Отзыв",
                    "created_at": "2026-12-05T12:00:00",
                }, {
                    "id": 17,
                    "author_name": "Другой пользователь",
                    "rating": 3,
                    "text": "Другой текст",
                    "created_at": "2026-12-04T12:00:00",
                }],
                3,
            ),
        ]

    def tearDown(self):
        clear_auth_session()

    def test_public_record_cards_show_admin_delete_and_archive_actions(self):
        for module, data, card_index in self.cases:
            with self.subTest(section=module.__name__):
                view = ft.ListView()
                with patch.object(module, "api_get", return_value=(data, None)):
                    load = module.build(self.page, view)
                    load()

                record_card = view.controls[card_index]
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
                self.page.pop_dialog.reset_mock()

    def test_regular_user_does_not_see_public_record_delete_buttons(self):
        set_auth_session("test-token", {"role": "client"})
        for module, data, card_index in self.cases:
            with self.subTest(section=module.__name__):
                view = ft.ListView()
                with patch.object(module, "api_get", return_value=(data, None)):
                    load = module.build(self.page, view)
                    load()

                record_card = view.controls[card_index]
                heading = record_card.content.content.controls[0]
                self.assertFalse(any(
                    isinstance(control, ft.IconButton)
                    for control in heading.controls
                ))

    def test_archive_action_uses_the_section_endpoint_and_refreshes(self):
        archive_requests = {
            memberships: (
                "/admin/memberships/1",
                ({"is_active": False},),
                {},
            ),
            schedule: (
                "/admin/classes/2",
                ({"is_cancelled": True},),
                {},
            ),
            trainers: (
                "/admin/trainers/3",
                ({"is_active": False},),
                {},
            ),
            directions: (
                "/admin/directions/4",
                ({"is_active": False},),
                {},
            ),
            competitions: (
                "/admin/competitions/5",
                ({"is_active": False},),
                {},
            ),
            promotions: (
                "/admin/promotions/15",
                ({"is_active": False},),
                {},
            ),
            reviews: (
                "/admin/reviews/6",
                (),
                {"params": {"action": "reject"}},
            ),
        }

        for module, data, card_index in self.cases:
            with self.subTest(section=module.__name__):
                view = ft.ListView()
                archive_path, archive_args, archive_kwargs = archive_requests[module]
                with (
                    patch.object(module, "api_get", return_value=(data, None)) as get,
                    patch.object(module, "api_patch", return_value=(None, None)) as patch_request,
                ):
                    load = module.build(self.page, view)
                    load()
                    heading = view.controls[card_index].content.content.controls[0]
                    heading.controls[-1].on_click(None)
                    dialog = self.page.show_dialog.call_args.args[0]
                    dialog.actions[2].on_click(None)

                    patch_request.assert_called_once_with(
                        f"{module.API_URL}{archive_path}",
                        *archive_args,
                        **archive_kwargs,
                    )
                    self.assertEqual(get.call_count, 2)

    def test_search_filters_all_public_sections_without_refetching(self):
        searches = {
            memberships: "абонемент",
            schedule: "тренировка",
            trainers: "тест",
            directions: "бокс",
            promotions: "летняя",
            competitions: "соревнование",
            reviews: "отзыв",
        }

        for module, data, card_index in self.cases:
            with self.subTest(section=module.__name__):
                view = ft.ListView()
                with patch.object(module, "api_get", return_value=(data, None)) as get:
                    load = module.build(self.page, view)
                    load()

                    search_field = next(
                        control for control in view.controls
                        if isinstance(control, ft.TextField)
                    )
                    self.assertEqual(get.call_count, 1)

                    search_field.value = searches[module]
                    search_field.on_change(None)

                    self.assertEqual(get.call_count, 1)
                    self.assertEqual(len(view.controls), card_index + 1)

                    search_field.value = "нет такой записи"
                    search_field.on_change(None)
                    self.assertEqual(
                        view.controls[-1].value,
                        "Ничего не найдено.",
                    )


if __name__ == "__main__":
    unittest.main()
