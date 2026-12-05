import json
import unittest
from unittest.mock import MagicMock, patch

import flet as ft
from requests import Response

from src.ui.helpers import (
    _response_error,
    admin_section_header,
    api_post_files,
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

    @patch("src.ui.helpers.requests.post")
    def test_api_post_files_uses_authenticated_multipart_request(self, post):
        response = MagicMock()
        response.ok = True
        response.json.return_value = {"id": 5}
        post.return_value = response
        set_auth_session("test-token", {"role": "client"})

        payload, err = api_post_files(
            "http://localhost:8000/upload",
            {"body": "Вложение"},
            [("photo.jpg", b"photo-bytes", "image/jpeg")],
        )

        self.assertIsNone(err)
        self.assertEqual(payload, {"id": 5})
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["data"], {"body": "Вложение"})
        self.assertEqual(
            kwargs["headers"],
            {"Authorization": "Bearer test-token"},
        )
        self.assertEqual(kwargs["files"][0][0], "files")
        self.assertEqual(kwargs["files"][0][1][0], "photo.jpg")


if __name__ == "__main__":
    unittest.main()
