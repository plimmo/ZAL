import unittest
from unittest.mock import MagicMock, patch

import flet as ft

from src.ui.helpers import clear_auth_session, set_auth_session
from src.ui.screens import moderation


class ModerationUITests(unittest.TestCase):
    def tearDown(self):
        clear_auth_session()

    @patch(
        "src.ui.screens.moderation.api_get",
        return_value=(
            [
                {
                    "id": 13,
                    "author_name": "Пользователь",
                    "rating": 5,
                    "text": "Отзыв для модерации",
                    "created_at": "2026-12-05T12:00:00",
                }
            ],
            None,
        ),
    )
    def test_review_has_delete_and_archive_confirmation(self, _api_get):
        set_auth_session("test-token", {"role": "admin"})
        page = MagicMock()
        view = ft.ListView()

        load = moderation.build(page, view)
        load()

        review_card = view.controls[2]
        delete_button = review_card.content.content.controls[0].controls[2]
        self.assertIsInstance(delete_button, ft.IconButton)
        delete_button.on_click(None)

        dialog = page.show_dialog.call_args.args[0]
        self.assertIsInstance(dialog, ft.AlertDialog)
        self.assertEqual(len(dialog.actions), 3)
        self.assertTrue(all(isinstance(action, ft.TextButton) for action in dialog.actions))

    @patch("src.ui.screens.moderation.api_get")
    def test_search_filters_pending_reviews_without_refetching(self, api_get):
        reviews = [
            {
                "id": 13,
                "author_name": "Пользователь",
                "rating": 5,
                "text": "Отзыв для модерации",
                "created_at": "2026-12-05T12:00:00",
            },
            {
                "id": 14,
                "author_name": "Другой автор",
                "rating": 3,
                "text": "Другой отзыв",
                "created_at": "2026-12-04T12:00:00",
            },
        ]
        api_get.return_value = (reviews, None)
        page = MagicMock()
        view = ft.ListView()

        load = moderation.build(page, view)
        load()
        search_field = view.controls[1]
        search_field.value = "пользователь"
        search_field.on_change(None)

        self.assertEqual(api_get.call_count, 1)
        self.assertEqual(len(view.controls), 3)


if __name__ == "__main__":
    unittest.main()
