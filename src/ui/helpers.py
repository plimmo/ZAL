import flet as ft
import requests

API_URL = "http://localhost:8000"
HARDCODED_USER_ID = 1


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


def card(content: ft.Control) -> ft.Card:
    return ft.Card(content=ft.Container(content=content, padding=15))


def error_text(msg: str) -> ft.Text:
    return ft.Text(f"Ошибка: {msg}", color=ft.Colors.RED_400)


def api_get(url: str):
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def api_post(url: str, payload: dict):
    try:
        r = requests.post(url, json=payload, timeout=5)
        if r.status_code == 200:
            return r.json(), None
        return None, r.json().get("detail", "Неизвестная ошибка")
    except Exception as e:
        return None, str(e)
