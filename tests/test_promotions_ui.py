import unittest
from unittest.mock import MagicMock, patch

import flet as ft

from src.ui.helpers import clear_auth_session, set_auth_session
from src.ui.screens import promotions


class PromotionsUITests(unittest.TestCase):
    def tearDown(self):
        clear_auth_session()

    @patch(
        "src.ui.screens.promotions.api_get",
        return_value=(
            [
                {
                    "id": 7,
                    "name": "Проверка",
                    "description": "Скидка для теста",
                    "discount_percent": 10,
                    "discount_fixed": None,
                }
            ],
            None,
        ),
    )
    def test_admin_sees_cross_and_confirmation_has_three_choices(self, _api_get):
        set_auth_session("test-token", {"role": "admin"})
        page = MagicMock()
        view = ft.ListView()

        load = promotions.build(page, view)
        load()

        promotion_card = view.controls[2]
        delete_button = promotion_card.content.content.controls[0].controls[2]
        self.assertIsInstance(delete_button, ft.IconButton)
        delete_button.on_click(None)

        dialog = page.show_dialog.call_args.args[0]
        self.assertIsInstance(dialog, ft.AlertDialog)
        self.assertTrue(dialog.modal)
        self.assertEqual(len(dialog.actions), 3)
        self.assertTrue(all(isinstance(action, ft.TextButton) for action in dialog.actions))

    @patch(
        "src.ui.screens.promotions.api_get",
        return_value=(
            [
                {
                    "id": 7,
                    "name": "Проверка",
                    "description": "Скидка для теста",
                    "discount_percent": 10,
                    "discount_fixed": None,
                }
            ],
            None,
        ),
    )
    def test_regular_user_does_not_get_delete_controls(self, _api_get):
        set_auth_session("test-token", {"role": "client"})
        page = MagicMock()
        view = ft.ListView()

        load = promotions.build(page, view)
        load()

        self.assertEqual(len(view.controls), 3)
        promotion_card = view.controls[2]
        self.assertEqual(len(promotion_card.content.content.controls[0].controls), 2)


if __name__ == "__main__":
    unittest.main()
