import io
import os
from os import PathLike

import flet as ft
import requests

API_URL = os.getenv("ZAL_API_URL", "http://localhost:8000")
_access_token = None
_current_user = None


def set_auth_session(access_token: str, user: dict):
    global _access_token, _current_user
    _access_token = access_token
    _current_user = user


def clear_auth_session():
    global _access_token, _current_user
    _access_token = None
    _current_user = None


def current_user():
    return _current_user


def _headers():
    if _access_token:
        return {"Authorization": f"Bearer {_access_token}"}
    return {}


def _response_error(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text or f"Ошибка API: HTTP {response.status_code}"
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, list):
            fields = {
                "identifier": "телефон или email",
                "password": "пароль",
                "email": "email",
                "new_password": "новый пароль",
            }
            for issue in detail:
                if not isinstance(issue, dict):
                    continue
                location = issue.get("loc") or []
                field = location[-1] if location else None
                if field in fields and issue.get("type") in {
                    "missing",
                    "string_too_short",
                }:
                    return f"Заполните поле «{fields[field]}»."
            return "Проверьте введённые данные."
        if detail:
            return str(detail)
    return f"Ошибка API: HTTP {response.status_code}"


def _request(method: str, url: str, payload=None, params=None):
    try:
        response = requests.request(
            method,
            url,
            json=payload,
            params=params,
            headers=_headers(),
            timeout=5,
        )
    except requests.RequestException as ex:
        return None, str(ex)

    if not response.ok:
        return None, _response_error(response)
    if response.status_code == 204:
        return None, None
    try:
        return response.json(), None
    except ValueError as ex:
        return None, f"Некорректный ответ API: {ex}"


def show_snack(page: ft.Page, message: str, success: bool = True):
    color = ft.Colors.GREEN_700 if success else ft.Colors.RED_700
    page.show_dialog(ft.SnackBar(
        content=ft.Text(message, color=ft.Colors.WHITE),
        bgcolor=color,
        duration=4000
    ))
    page.update()


def section_title(text: str) -> ft.Text:
    return ft.Text(text, size=22, weight=ft.FontWeight.BOLD)


def matches_search(query, *values) -> bool:
    normalized_query = str(query or "").strip().casefold()
    return not normalized_query or any(
        normalized_query in str(value).casefold()
        for value in values
        if value is not None
    )


def admin_section_header(text: str, on_manage=None) -> ft.Row:
    controls = [section_title(text)]
    user = current_user()
    if on_manage and user and user.get("role") == "admin":
        controls.append(ft.OutlinedButton("Управлять", on_click=on_manage))
    return ft.Row(
        controls,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def confirm_delete_or_archive(
    page: ft.Page,
    question: str,
    on_delete,
    on_archive,
):
    def run_action(action):
        def handle(e):
            page.pop_dialog()
            action()

        return handle

    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text("Удаление записи"),
        content=ft.Text(question),
        actions=[
            ft.TextButton("Да", on_click=run_action(on_delete)),
            ft.TextButton(
                "Нет",
                on_click=lambda e: (page.pop_dialog(), page.update()),
            ),
            ft.TextButton("Архивировать", on_click=run_action(on_archive)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def card(content: ft.Control) -> ft.Card:
    return ft.Card(content=ft.Container(content=content, padding=15))


def error_text(msg: str) -> ft.Text:
    return ft.Text(f"Ошибка: {msg}", color=ft.Colors.RED_400)


def api_get(url: str):
    return _request("GET", url)


def api_post(url: str, payload: dict):
    return _request("POST", url, payload)


def api_post_files(
    url: str,
    payload: dict,
    files: list[tuple[str, str | bytes | PathLike[str], str]],
):
    streams = []
    try:
        multipart_files = []
        for filename, source, content_type in files:
            if isinstance(source, bytes):
                stream = io.BytesIO(source)
            else:
                stream = open(source, "rb")
            streams.append(stream)
            multipart_files.append((
                "files",
                (filename, stream, content_type),
            ))
        response = requests.post(
            url,
            data=payload,
            files=multipart_files,
            headers=_headers(),
            timeout=(5, 120),
        )
    except (OSError, requests.RequestException) as ex:
        return None, str(ex)
    finally:
        for stream in streams:
            stream.close()

    if not response.ok:
        return None, _response_error(response)
    try:
        return response.json(), None
    except ValueError as ex:
        return None, f"Некорректный ответ API: {ex}"


def api_get_bytes(url: str):
    try:
        response = requests.get(
            url,
            headers=_headers(),
            timeout=(5, 60),
        )
    except requests.RequestException as ex:
        return None, str(ex)
    if not response.ok:
        return None, _response_error(response)
    return response.content, None


def api_patch(url: str, payload=None, params=None):
    return _request("PATCH", url, payload, params)


def api_delete(url: str):
    return _request("DELETE", url)
