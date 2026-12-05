import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, MagicMock, patch

import flet as ft

from src.ui.helpers import clear_auth_session, set_auth_session
from src.ui.screens import support


class SupportUITests(unittest.TestCase):
    def tearDown(self):
        clear_auth_session()

    @patch("src.ui.screens.support.api_post")
    @patch("src.ui.screens.support.api_get")
    def test_client_can_create_and_reply_to_private_support_conversation(
        self,
        api_get,
        api_post,
    ):
        set_auth_session("test-token", {"role": "client"})
        page = MagicMock()
        page.run_task.return_value = MagicMock()
        view = ft.ListView()
        conversation = {
            "id": 21,
            "user_id": 1,
            "subject": "Вопрос",
            "status": "OPEN",
            "created_at": "2026-12-05T10:00:00",
            "updated_at": "2026-12-05T10:00:00",
        }
        message = {
            "id": 31,
            "sender_name": "Пользователь",
            "sender_role": "client",
            "body": "Вопрос по абонементу",
            "created_at": "2026-12-05T10:00:00",
        }
        sent_message = {
            "id": 32,
            "sender_name": "Пользователь",
            "sender_role": "client",
            "body": "Продолжение",
            "created_at": "2026-12-05T10:05:00",
        }
        api_get.side_effect = [
            ([], None),
            ([message], None),
            ([message], None),
        ]
        api_post.side_effect = [
            (conversation, None),
            (sent_message, None),
        ]
        load = support.build(page, view, screen_is_active=lambda: False)
        load()

        view.controls[1].on_click(None)
        dialog = page.show_dialog.call_args.args[0]
        dialog.content.controls[0].value = "Вопрос"
        dialog.content.controls[1].value = "Вопрос по абонементу"
        dialog.actions[1].on_click(None)

        api_post.assert_called_once_with(
            f"{support.API_URL}/support/conversations",
            {"subject": "Вопрос", "message": "Вопрос по абонементу"},
        )
        self.assertEqual(api_get.call_args_list[0].args[0],
                         f"{support.API_URL}/support/conversations")
        self.assertEqual(api_get.call_args_list[1].args[0],
                         f"{support.API_URL}/support/conversations/21/messages")

        composer = view.controls[-1]
        message_field = composer.controls[0]
        self.assertEqual(composer.controls[1].icon, ft.Icons.ATTACH_FILE)
        self.assertTrue(message_field.shift_enter)
        message_field.value = "Черновик во время обновления"
        view.controls[0].controls[-1].on_click(None)
        self.assertIs(view.controls[-1].controls[0], message_field)
        self.assertEqual(message_field.value, "Черновик во время обновления")

        composer.controls[0].value = "Продолжение"
        composer.controls[0].on_submit(None)

        self.assertEqual(api_post.call_count, 2)
        api_post.assert_called_with(
            f"{support.API_URL}/support/conversations/21/messages",
            {"body": "Продолжение"},
        )
        self.assertEqual(
            view.controls[1].controls[-1].content.content.controls[1].value,
            "Продолжение",
        )
        self.assertEqual(
            page.show_dialog.call_args.args[0].content.value,
            "Сообщение отправлено",
        )

        composer = view.controls[-1]
        composer.controls[0].value = "Повторная попытка"
        api_post.side_effect = None
        api_post.return_value = (None, "Сервер недоступен")
        composer.controls[-1].on_click(None)
        self.assertEqual(view.controls[-1].controls[0].value, "Повторная попытка")
        self.assertEqual(
            page.show_dialog.call_args.args[0].content.value,
            "Сервер недоступен",
        )

    @patch("src.ui.screens.support.api_get")
    def test_admin_inbox_uses_admin_endpoints(self, api_get):
        set_auth_session("test-token", {"role": "admin"})
        page = MagicMock()
        view = ft.ListView()
        conversation = {
            "id": 22,
            "user_id": 2,
            "subject": "Оплата",
            "status": "OPEN",
            "requester_name": "Клиент",
            "created_at": "2026-12-05T10:00:00",
            "updated_at": "2026-12-05T10:00:00",
        }
        api_get.side_effect = [
            ([conversation], None),
            ([], None),
        ]
        load = support.build(page, view, screen_is_active=lambda: False)
        load()

        open_button = view.controls[1].content.content.controls[-1]
        open_button.on_click(None)

        self.assertEqual(
            api_get.call_args_list[0].args[0],
            f"{support.API_URL}/admin/support/conversations",
        )
        self.assertEqual(
            api_get.call_args_list[1].args[0],
            f"{support.API_URL}/admin/support/conversations/22/messages",
        )
        self.assertTrue(any(
            isinstance(control, ft.OutlinedButton)
            for control in view.controls
        ))
        self.assertEqual(
            view.controls[-1].controls[1].icon,
            ft.Icons.ATTACH_FILE,
        )
        self.assertEqual(
            next(
                control.text
                for control in view.controls
                if isinstance(control, ft.OutlinedButton)
            ),
            "Закрыть обращение",
        )

    @patch("src.ui.screens.support.api_post_files")
    @patch("src.ui.screens.support.api_get")
    @patch("src.ui.screens.support.ft.FilePicker")
    def test_client_can_attach_a_file_to_a_message(
        self,
        file_picker_factory,
        api_get,
        api_post_files,
    ):
        set_auth_session("test-token", {"role": "client"})
        page = MagicMock()

        def run_task(task, *args):
            asyncio.run(task(*args))
            return MagicMock()

        page.run_task.side_effect = run_task
        view = ft.ListView()
        conversation = {
            "id": 29,
            "user_id": 1,
            "subject": "Фото",
            "status": "OPEN",
            "created_at": "2026-12-05T10:00:00",
            "updated_at": "2026-12-05T10:00:00",
        }
        api_get.side_effect = [([conversation], None), ([], None)]
        api_post_files.return_value = ({
            "id": 48,
            "sender_name": "Пользователь",
            "sender_role": "client",
            "body": "Посмотрите",
            "created_at": "2026-12-05T10:05:00",
            "attachments": [],
        }, None)
        picker = file_picker_factory.return_value
        picker.pick_files = AsyncMock(return_value=[
            SimpleNamespace(
                name="progress.jpg",
                size=10,
                path=None,
                bytes=b"image-data",
            ),
        ])

        load = support.build(page, view, screen_is_active=lambda: False)
        load()
        open_button = view.controls[2].content.content.controls[-1]
        open_button.on_click(None)
        composer = view.controls[-1]
        composer.controls[1].on_click(None)

        message_field = view.controls[-1].controls[0]
        message_field.value = "Посмотрите"
        view.controls[-1].controls[-1].on_click(None)
        api_post_files.assert_called_once_with(
            f"{support.API_URL}/support/conversations/29/messages/attachments",
            {"body": "Посмотрите"},
            [("progress.jpg", b"image-data", "image/jpeg")],
        )

    @patch("src.ui.screens.support.api_get_bytes")
    @patch("src.ui.screens.support.api_get")
    @patch("src.ui.screens.support.ft.FilePicker")
    def test_image_attachments_render_an_inline_preview(
        self,
        _file_picker_factory,
        api_get,
        api_get_bytes,
    ):
        set_auth_session("test-token", {"role": "client"})
        page = MagicMock()
        page.run_task.return_value = MagicMock()
        view = ft.ListView()
        conversation = {
            "id": 33,
            "user_id": 1,
            "subject": "Изображение",
            "status": "OPEN",
            "created_at": "2026-12-05T10:00:00",
            "updated_at": "2026-12-05T10:00:00",
        }
        attachment = {
            "id": 61,
            "filename": "progress.png",
            "content_type": "image/png",
            "size": 12,
            "download_url": "/support/attachments/61/download",
        }
        message = {
            "id": 62,
            "sender_name": "Пользователь",
            "sender_role": "client",
            "body": "Результат",
            "created_at": "2026-12-05T10:05:00",
            "attachments": [attachment],
        }
        image_bytes = b"png-image-data"
        api_get.side_effect = [([conversation], None), ([message], None)]
        api_get_bytes.return_value = (image_bytes, None)

        support.build(page, view, screen_is_active=lambda: True)()
        open_button = view.controls[2].content.content.controls[-1]
        open_button.on_click(None)

        task_names = [
            call.args[0].__name__
            for call in page.run_task.call_args_list
        ]
        self.assertIn("load_image_preview", task_names)
        preview_call = next(
            call for call in page.run_task.call_args_list
            if call.args[0].__name__ == "load_image_preview"
        )
        preview_task, selected_attachment, conversation_id = (
            preview_call.args
        )
        self.assertEqual(selected_attachment["id"], attachment["id"])
        self.assertEqual(conversation_id, conversation["id"])
        asyncio.run(preview_task(selected_attachment, conversation_id))

        message_card = view.controls[1].controls[0]
        message_content = message_card.content.content
        image = next(
            control
            for control in message_content.controls
            if isinstance(control, ft.Image)
        )
        self.assertEqual(image.src, image_bytes)
        self.assertEqual(image.fit, ft.BoxFit.CONTAIN)
        download_button = next(
            control
            for control in message_content.controls
            if isinstance(control, ft.TextButton)
        )
        self.assertIn("progress.png", download_button.content)
        api_get_bytes.assert_called_once_with(
            f"{support.API_URL}{attachment['download_url']}",
        )

    @patch("src.ui.screens.support.fta.Audio")
    @patch("src.ui.screens.support.api_get_bytes")
    @patch("src.ui.screens.support.api_get")
    @patch("src.ui.screens.support.ft.FilePicker")
    def test_audio_attachment_can_be_played_in_the_conversation(
        self,
        _file_picker_factory,
        api_get,
        api_get_bytes,
        audio_factory,
    ):
        set_auth_session("test-token", {"role": "client"})
        page = MagicMock()

        def run_task(task, *args):
            asyncio.run(task(*args))
            return MagicMock()

        page.run_task.side_effect = run_task
        view = ft.ListView()
        conversation = {
            "id": 35,
            "user_id": 1,
            "subject": "Трек",
            "status": "OPEN",
            "created_at": "2026-12-05T10:00:00",
            "updated_at": "2026-12-05T10:00:00",
        }
        attachment = {
            "id": 71,
            "filename": "warmup.mp3",
            "content_type": "audio/mpeg",
            "size": 20,
            "download_url": "/support/attachments/71/download",
        }
        message = {
            "id": 72,
            "sender_name": "Пользователь",
            "sender_role": "client",
            "body": "Разминка",
            "created_at": "2026-12-05T10:05:00",
            "attachments": [attachment],
        }
        api_get.side_effect = [([conversation], None), ([message], None)]
        api_get_bytes.return_value = (b"audio-content", None)
        audio_factory.return_value.play = AsyncMock()

        support.build(page, view, screen_is_active=lambda: False)()
        view.controls[2].content.content.controls[-1].on_click(None)

        message_content = view.controls[1].controls[0].content.content
        audio_row = next(
            control
            for control in message_content.controls
            if isinstance(control, ft.Row)
            and any(
                isinstance(child, ft.IconButton)
                and child.icon in {ft.Icons.PLAY_ARROW, ft.Icons.PAUSE}
                for child in control.controls
            )
        )
        play_button = audio_row.controls[0]
        play_button.on_click(None)

        api_get_bytes.assert_called_once_with(
            f"{support.API_URL}{attachment['download_url']}",
        )
        audio_factory.assert_called_once_with(
            src=b"audio-content",
            autoplay=False,
            release_mode=support.fta.ReleaseMode.STOP,
            on_state_change=ANY,
        )
        audio_factory.return_value.play.assert_awaited_once_with()
        self.assertEqual(play_button.icon, ft.Icons.PAUSE)


if __name__ == "__main__":
    unittest.main()
