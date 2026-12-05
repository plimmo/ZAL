import json
import unittest

import flet as ft
from requests import Response

from src.ui.helpers import (
    _response_error,
    admin_section_header,
    clear_auth_session,
    set_auth_session,
)


class UIHelperTests(unittest.TestCase):
    def test_validation_errors_are_shown_as_readable_text(self):
        response = Response()
        response.status_code = 422
        response._content = json.dumps(
            {
                "detail": [
                    {
                        "type": "string_too_short",
                        "loc": ["body", "password"],
                        "msg": "String should have at least 1 character",
                    },
                ],
            }
        ).encode("utf-8")
        response._content_consumed = True

        self.assertEqual(_response_error(response), "Заполните поле «пароль».")

    def test_unknown_validation_error_does_not_render_raw_payload(self):
        response = Response()
        response.status_code = 422
        response._content = json.dumps(
            {"detail": [{"type": "value_error", "loc": ["body", "email"]}]}
        ).encode("utf-8")
        response._content_consumed = True

        self.assertEqual(_response_error(response), "Проверьте введённые данные.")

    def test_section_management_button_is_admin_only(self):
        try:
            set_auth_session("test-token", {"role": "client"})
            self.assertEqual(
                len(admin_section_header("Тренеры", lambda e: None).controls),
                1,
            )

            set_auth_session("test-token", {"role": "admin"})
            header = admin_section_header("Тренеры", lambda e: None)
            self.assertEqual(len(header.controls), 2)
            self.assertIsInstance(header.controls[1], ft.OutlinedButton)
        finally:
            clear_auth_session()


if __name__ == "__main__":
    unittest.main()
