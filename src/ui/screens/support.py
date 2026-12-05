import asyncio
import mimetypes

import flet as ft
import flet_audio as fta

from src.ui.helpers import (
    API_URL,
    api_get,
    api_get_bytes,
    api_patch,
    api_post,
    api_post_files,
    card,
    current_user,
    error_text,
    section_title,
    show_snack,
)

MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
MAX_ATTACHMENTS_PER_MESSAGE = 5
ALLOWED_ATTACHMENT_EXTENSIONS = [
    "jpg", "jpeg", "png", "gif", "webp", "mp4", "mov", "webm",
    "mp3", "m4a", "aac", "wav", "ogg",
    "pdf", "txt", "csv", "doc", "docx", "xls", "xlsx",
]


def build(page: ft.Page, view: ft.ListView, screen_is_active=None):
    if screen_is_active is None:
        screen_is_active = lambda: True

    selected_conversation = [None]
    cached_messages = [None]
    conversation_ui = [None]
    polling_generation = [0]
    polling_futures = set()
    image_preview_cache = {}
    image_preview_loading = set()
    image_preview_errors = {}
    audio_players = {}
    audio_playing = set()
    audio_buttons = {}
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    def is_admin():
        user = current_user()
        return bool(user and user.get("role") == "admin")

    def conversation_url(conversation_id):
        prefix = "/admin" if is_admin() else ""
        return f"{API_URL}{prefix}/support/conversations/{conversation_id}"

    def open_conversation(conversation):
        selected_conversation[0] = conversation
        cached_messages[0] = None
        conversation_ui[0] = None
        image_preview_cache.clear()
        image_preview_loading.clear()
        image_preview_errors.clear()
        render_conversation()
        start_polling()

    def create_conversation(e):
        subject = ft.TextField(label="Тема", max_length=120)
        first_message = ft.TextField(
            label="Сообщение",
            multiline=True,
            min_lines=3,
            max_lines=6,
            max_length=5000,
        )

        def submit(e):
            payload = {
                "subject": subject.value or "",
                "message": first_message.value or "",
            }
            conversation, err = api_post(
                f"{API_URL}/support/conversations",
                payload,
            )
            if err:
                show_snack(page, err, success=False)
                return
            page.pop_dialog()
            open_conversation(conversation)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Новое обращение"),
            content=ft.Column([subject, first_message], tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton(
                    "Отмена",
                    on_click=lambda e: (page.pop_dialog(), page.update()),
                ),
                ft.FilledButton("Отправить", on_click=submit),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def render_inbox(result=None):
        admin = is_admin()
        view.controls.clear()
        view.controls.append(ft.Row([
            section_title("Обращения в поддержку"),
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Обновить список",
                on_click=lambda e: load(),
            ),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        if not admin:
            view.controls.append(ft.FilledButton(
                "Новое обращение",
                icon=ft.Icons.ADD,
                on_click=create_conversation,
            ))

        url = (
            f"{API_URL}/admin/support/conversations"
            if admin
            else f"{API_URL}/support/conversations"
        )
        conversations, err = result if result is not None else api_get(url)
        if err:
            view.controls.append(error_text(err))
        elif not conversations:
            message = (
                "Обращений пока нет."
                if admin
                else "У вас пока нет обращений в поддержку."
            )
            view.controls.append(ft.Text(message, color=ft.Colors.GREY_500))
        else:
            for conversation in conversations:
                status_label = (
                    "Открыто"
                    if conversation["status"] == "OPEN"
                    else "Закрыто"
                )
                requester = conversation.get("requester_name")
                details = [status_label]
                if admin and requester:
                    details.insert(0, requester)
                view.controls.append(card(ft.Column([
                    ft.Text(
                        conversation["subject"],
                        size=16,
                        weight=ft.FontWeight.W_600,
                    ),
                    ft.Text(
                        " · ".join(details),
                        color=ft.Colors.GREY_400,
                        size=12,
                    ),
                    ft.Text(
                        str(conversation["updated_at"]).replace("T", " ")[:16],
                        color=ft.Colors.GREY_500,
                        size=11,
                    ),
                    ft.OutlinedButton(
                        "Открыть",
                        on_click=lambda e, row=conversation: open_conversation(row),
                    ),
                ])))
        page.update()

    def change_status(e):
        conversation = selected_conversation[0]
        if conversation is None:
            return
        new_status = (
            "CLOSED"
            if conversation["status"] == "OPEN"
            else "OPEN"
        )
        updated, err = api_patch(
            conversation_url(conversation["id"]),
            {"status": new_status},
        )
        if err:
            show_snack(page, err, success=False)
            return
        selected_conversation[0] = updated
        conversation_ui[0] = None
        show_snack(
            page,
            "Обращение закрыто" if new_status == "CLOSED" else "Обращение открыто",
        )
        render_conversation()

    async def choose_attachments(state):
        try:
            selected = await file_picker.pick_files(
                dialog_title="Выберите файлы",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=ALLOWED_ATTACHMENT_EXTENSIONS,
                allow_multiple=True,
                with_data=True,
            )
        except (OSError, RuntimeError, ValueError) as ex:
            show_snack(page, f"Не удалось открыть выбор файлов: {ex}", success=False)
            return
        if not selected:
            return

        pending = state["pending_files"]
        if len(pending) + len(selected) > MAX_ATTACHMENTS_PER_MESSAGE:
            show_snack(
                page,
                f"Можно прикрепить не более {MAX_ATTACHMENTS_PER_MESSAGE} файлов.",
                success=False,
            )
            return
        selected_items = []
        for selected_file in selected:
            if selected_file.size > MAX_ATTACHMENT_BYTES:
                show_snack(
                    page,
                    f"Файл «{selected_file.name}» превышает лимит 25 МБ.",
                    success=False,
                )
                return
            source = selected_file.bytes or selected_file.path
            if source is None:
                show_snack(
                    page,
                    f"Не удалось прочитать файл «{selected_file.name}».",
                    success=False,
                )
                return
            selected_items.append({
                "name": selected_file.name,
                "size": selected_file.size,
                "source": source,
            })
        pending.extend(selected_items)

        state["message_field"].helper_text = "Прикреплено: " + ", ".join(
            item["name"] for item in pending
        )
        state["clear_files_button"].visible = True
        page.update()

    def clear_attachments(state):
        state["pending_files"].clear()
        state["message_field"].helper_text = None
        state["clear_files_button"].visible = False
        page.update()

    async def download_attachment(attachment):
        content, err = await asyncio.to_thread(
            api_get_bytes,
            f"{API_URL}{attachment['download_url']}",
        )
        if err:
            show_snack(page, err, success=False)
            return
        try:
            saved_path = await file_picker.save_file(
                dialog_title="Сохранить вложение",
                file_name=attachment["filename"],
                src_bytes=content,
            )
        except (OSError, RuntimeError, ValueError) as ex:
            show_snack(page, f"Не удалось сохранить файл: {ex}", success=False)
            return
        if saved_path:
            show_snack(page, "Файл сохранён")

    async def load_image_preview(attachment, conversation_id):
        attachment_id = attachment["id"]
        content, err = await asyncio.to_thread(
            api_get_bytes,
            f"{API_URL}{attachment['download_url']}",
        )
        image_preview_loading.discard(attachment_id)
        if (
            selected_conversation[0] is None
            or selected_conversation[0]["id"] != conversation_id
        ):
            return
        if err:
            image_preview_errors[attachment_id] = err
        else:
            image_preview_cache[attachment_id] = content
        if screen_is_active():
            render_conversation((cached_messages[0] or [], None))

    def image_preview_control(attachment, conversation_id):
        if not attachment["content_type"].startswith("image/"):
            return None

        attachment_id = attachment["id"]
        image_data = image_preview_cache.get(attachment_id)
        if image_data:
            return ft.Image(
                src=image_data,
                width=260,
                height=220,
                fit=ft.BoxFit.CONTAIN,
                border_radius=8,
                cache_width=600,
                cache_height=500,
            )

        if attachment_id in image_preview_errors:
            return ft.Text(
                "Не удалось загрузить предпросмотр. Файл можно скачать ниже.",
                color=ft.Colors.GREY_500,
                size=12,
            )

        if attachment_id not in image_preview_loading:
            image_preview_loading.add(attachment_id)
            page.run_task(
                load_image_preview,
                attachment,
                conversation_id,
            )
        return ft.Row([
            ft.ProgressRing(width=18, height=18, stroke_width=2),
            ft.Text("Загрузка изображения…", color=ft.Colors.GREY_500, size=12),
        ], spacing=8)

    def update_audio_state(attachment_id, state):
        if state == fta.AudioState.PLAYING:
            audio_playing.add(attachment_id)
        else:
            audio_playing.discard(attachment_id)
        button = audio_buttons.get(attachment_id)
        if button is not None:
            button.icon = (
                ft.Icons.PAUSE
                if attachment_id in audio_playing
                else ft.Icons.PLAY_ARROW
            )
            button.tooltip = (
                "Приостановить"
                if attachment_id in audio_playing
                else "Воспроизвести"
            )
            page.update()

    async def toggle_audio(attachment, button):
        attachment_id = attachment["id"]
        player = audio_players.get(attachment_id)
        try:
            if attachment_id in audio_playing and player is not None:
                await player.pause()
                audio_playing.discard(attachment_id)
                button.icon = ft.Icons.PLAY_ARROW
                button.tooltip = "Воспроизвести"
                page.update()
                return

            for playing_id in tuple(audio_playing):
                playing_player = audio_players.get(playing_id)
                if playing_player is not None:
                    await playing_player.pause()
                audio_playing.discard(playing_id)

            if player is None:
                content, err = await asyncio.to_thread(
                    api_get_bytes,
                    f"{API_URL}{attachment['download_url']}",
                )
                if err:
                    show_snack(page, err, success=False)
                    return
                player = fta.Audio(
                    src=content,
                    autoplay=False,
                    release_mode=fta.ReleaseMode.STOP,
                    on_state_change=lambda event, item_id=attachment_id: (
                        update_audio_state(item_id, event.state)
                    ),
                )
                audio_players[attachment_id] = player
                page.services.append(player)

            await player.play()
            audio_playing.add(attachment_id)
            button.icon = ft.Icons.PAUSE
            button.tooltip = "Приостановить"
            page.update()
        except (OSError, RuntimeError, TimeoutError) as ex:
            audio_playing.discard(attachment_id)
            button.icon = ft.Icons.PLAY_ARROW
            button.tooltip = "Воспроизвести"
            show_snack(page, f"Не удалось воспроизвести аудио: {ex}", success=False)

    def attachment_controls(attachment):
        controls = []
        if attachment["content_type"].startswith("audio/"):
            attachment_id = attachment["id"]

            def play_audio(e):
                page.run_task(toggle_audio, attachment, play_button)

            play_button = ft.IconButton(
                icon=(
                    ft.Icons.PAUSE
                    if attachment_id in audio_playing
                    else ft.Icons.PLAY_ARROW
                ),
                tooltip=(
                    "Приостановить"
                    if attachment_id in audio_playing
                    else "Воспроизвести"
                ),
                on_click=play_audio,
            )
            audio_buttons[attachment_id] = play_button
            controls.append(ft.Row([
                play_button,
                ft.Text(attachment["filename"], expand=True),
            ]))
        controls.append(ft.TextButton(
            f"{attachment['filename']} "
            f"({attachment['size'] / (1024 * 1024):.1f} МБ)",
            icon=ft.Icons.DOWNLOAD,
            on_click=lambda e, item=attachment: page.run_task(
                download_attachment,
                item,
            ),
        ))
        return controls

    def send_message(e, field, button):
        conversation = selected_conversation[0]
        if conversation is None:
            return
        state = conversation_ui[0]
        pending_files = state["pending_files"]
        if not (field.value or "").strip() and not pending_files:
            show_snack(page, "Введите сообщение или прикрепите файл.", success=False)
            return
        button.disabled = True
        page.update()
        message_url = f"{conversation_url(conversation['id'])}/messages"
        if pending_files:
            files = [
                (
                    item["name"],
                    item["source"],
                    mimetypes.guess_type(item["name"])[0]
                    or "application/octet-stream",
                )
                for item in pending_files
            ]
            sent_message, err = api_post_files(
                f"{message_url}/attachments",
                {"body": field.value or ""},
                files,
            )
        else:
            sent_message, err = api_post(
                message_url,
                {"body": field.value or ""},
            )
        if err:
            show_snack(page, err, success=False)
        else:
            field.value = ""
            field.helper_text = None
            pending_files.clear()
            state["clear_files_button"].visible = False
            messages = list(cached_messages[0] or [])
            if not any(item["id"] == sent_message["id"] for item in messages):
                messages.append(sent_message)
            cached_messages[0] = messages
            show_snack(page, "Сообщение отправлено")
            render_conversation((messages, None))
        button.disabled = False
        page.update()

    def render_conversation(result=None):
        conversation = selected_conversation[0]
        if conversation is None:
            render_inbox()
            return

        admin = is_admin()
        messages, err = (
            result
            if result is not None
            else api_get(f"{conversation_url(conversation['id'])}/messages")
        )
        if err:
            if conversation_ui[0] is None:
                status_text = ft.Text(
                    "Открыто" if conversation["status"] == "OPEN" else "Закрыто",
                    color=ft.Colors.GREY_400,
                    size=12,
                )
                messages_column = ft.Column(spacing=10)
                state = {
                    "conversation_id": conversation["id"],
                    "status_text": status_text,
                    "messages_column": messages_column,
                    "status_button": None,
                    "message_field": None,
                    "send_button": None,
                    "pending_files": [],
                    "clear_files_button": None,
                }
                view.controls = [
                    ft.Row([
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            tooltip="К списку обращений",
                            on_click=lambda e: load(),
                        ),
                        ft.Column([
                            ft.Text(
                                conversation["subject"],
                                size=18,
                                weight=ft.FontWeight.W_600,
                            ),
                            status_text,
                        ], expand=True, spacing=2),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            tooltip="Обновить сообщения",
                            on_click=lambda e: render_conversation(),
                        ),
                    ]),
                    messages_column,
                ]
                messages_column.controls = [error_text(err)]
            else:
                conversation_ui[0]["messages_column"].controls = [error_text(err)]
        else:
            if cached_messages[0] is not None:
                messages_by_id = {
                    message["id"]: message
                    for message in cached_messages[0]
                }
                messages_by_id.update({
                    message["id"]: message
                    for message in messages
                })
                messages = sorted(
                    messages_by_id.values(),
                    key=lambda message: (
                        message["created_at"],
                        message["id"],
                    ),
                )
            cached_messages[0] = messages
            state = conversation_ui[0]
            if state is None or state["conversation_id"] != conversation["id"]:
                status_text = ft.Text(
                    "Открыто" if conversation["status"] == "OPEN" else "Закрыто",
                    color=ft.Colors.GREY_400,
                    size=12,
                )
                messages_column = ft.Column(spacing=10)
                state = {
                    "conversation_id": conversation["id"],
                    "status_text": status_text,
                    "messages_column": messages_column,
                    "status_button": None,
                    "message_field": None,
                    "send_button": None,
                    "pending_files": [],
                    "clear_files_button": None,
                }
                controls = [
                    ft.Row([
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            tooltip="К списку обращений",
                            on_click=lambda e: load(),
                        ),
                        ft.Column([
                            ft.Text(
                                conversation["subject"],
                                size=18,
                                weight=ft.FontWeight.W_600,
                            ),
                            status_text,
                        ], expand=True, spacing=2),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            tooltip="Обновить сообщения",
                            on_click=lambda e: render_conversation(),
                        ),
                    ]),
                    messages_column,
                ]

                if admin:
                    state["status_button"] = ft.OutlinedButton(
                        "Закрыть обращение"
                        if conversation["status"] == "OPEN"
                        else "Открыть обращение",
                        on_click=change_status,
                    )
                    controls.append(state["status_button"])

                if conversation["status"] == "OPEN":
                    message_field = ft.TextField(
                        label="Ваше сообщение",
                        multiline=True,
                        min_lines=2,
                        max_lines=4,
                        max_length=5000,
                        shift_enter=True,
                        expand=True,
                    )
                    send_button = ft.FilledButton(
                        "Отправить",
                        icon=ft.Icons.SEND,
                        on_click=lambda e: send_message(
                            e,
                            message_field,
                            send_button,
                        ),
                    )
                    message_field.on_submit = lambda e: send_message(
                        e,
                        message_field,
                        send_button,
                    )
                    state["message_field"] = message_field
                    state["send_button"] = send_button
                    clear_files_button = ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        tooltip="Убрать прикреплённые файлы",
                        visible=False,
                        on_click=lambda e, current_state=state: clear_attachments(
                            current_state,
                        ),
                    )
                    state["clear_files_button"] = clear_files_button
                    attach_button = ft.IconButton(
                        icon=ft.Icons.ATTACH_FILE,
                        tooltip="Прикрепить файл (до 5 файлов, по 25 МБ)",
                        on_click=lambda e, current_state=state: page.run_task(
                            choose_attachments,
                            current_state,
                        ),
                    )
                    controls.append(ft.Row([
                        message_field,
                        attach_button,
                        clear_files_button,
                        send_button,
                    ]))
                elif not admin:
                    controls.append(ft.Text(
                        "Обращение закрыто. Чтобы продолжить, создайте новое.",
                        color=ft.Colors.GREY_500,
                    ))

                conversation_ui[0] = state
                view.controls = controls

            state["status_text"].value = (
                "Открыто" if conversation["status"] == "OPEN" else "Закрыто"
            )
            if state["status_button"] is not None:
                state["status_button"].text = (
                    "Закрыть обращение"
                    if conversation["status"] == "OPEN"
                    else "Открыть обращение"
                )
            state["messages_column"].controls = []
            audio_buttons.clear()
            for message in messages:
                sender_label = (
                    "Администратор"
                    if message["sender_role"] == "admin"
                    else message["sender_name"]
                )
                previews = [
                    preview
                    for attachment in message.get("attachments", [])
                    if (
                        preview := image_preview_control(
                            attachment,
                            conversation["id"],
                        )
                    ) is not None
                ]
                state["messages_column"].controls.append(card(ft.Column([
                    ft.Row([
                        ft.Text(
                            sender_label,
                            weight=ft.FontWeight.W_600,
                            expand=True,
                        ),
                        ft.Text(
                            str(message["created_at"]).replace("T", " ")[:16],
                            color=ft.Colors.GREY_500,
                            size=11,
                        ),
                    ]),
                    ft.Text(message["body"], color=ft.Colors.GREY_200),
                    *previews,
                    *[
                        control
                        for attachment in message.get("attachments", [])
                        for control in attachment_controls(attachment)
                    ],
                ])))
        page.update()

    async def poll_screen(generation):
        while (
            polling_generation[0] == generation
            and screen_is_active()
        ):
            await asyncio.sleep(5)
            if (
                polling_generation[0] != generation
                or not screen_is_active()
            ):
                return

            conversation = selected_conversation[0]
            if conversation is None:
                url = (
                    f"{API_URL}/admin/support/conversations"
                    if is_admin()
                    else f"{API_URL}/support/conversations"
                )
                result = await asyncio.to_thread(api_get, url)
                if polling_generation[0] == generation and screen_is_active():
                    render_inbox(result)
            else:
                result = await asyncio.to_thread(
                    api_get,
                    f"{conversation_url(conversation['id'])}/messages",
                )
                if polling_generation[0] == generation and screen_is_active():
                    render_conversation(result)

    def start_polling():
        polling_generation[0] += 1
        future = page.run_task(poll_screen, polling_generation[0])
        polling_futures.add(future)
        future.add_done_callback(polling_futures.discard)

    def load():
        polling_generation[0] += 1
        selected_conversation[0] = None
        cached_messages[0] = None
        conversation_ui[0] = None
        image_preview_cache.clear()
        image_preview_loading.clear()
        image_preview_errors.clear()
        render_inbox()
        start_polling()

    return load
