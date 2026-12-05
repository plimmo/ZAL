import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    show_snack,
    card,
    error_text,
    api_get,
    api_post,
)


def build(page: ft.Page, view: ft.ListView, manage_cb=None):

    def register_competition(e, competition_id):
        payload = {"competition_id": competition_id}
        data, err = api_post(f"{API_URL}/competitions/register", payload)
        if err:
            show_snack(page, f"{err}", success=False)
        else:
            show_snack(page, data["message"])

    def load():
        view.controls.clear()
        view.controls.append(admin_section_header("Соревнования", manage_cb))
        data, err = api_get(f"{API_URL}/competitions")
        if err:
            view.controls.append(error_text(err))
        else:
            for c in data:
                status_text = "Регистрация открыта" if c["is_open"] else "Регистрация закрыта"
                status_color = ft.Colors.GREEN_400 if c["is_open"] else ft.Colors.GREY_500
                row_controls = [ft.Text(status_text, color=status_color, size=12)]
                if c["is_open"]:
                    row_controls.append(ft.FilledButton(
                        "Участвовать",
                        on_click=lambda e, cid=c["id"]: register_competition(e, cid)
                    ))
                view.controls.append(card(ft.Column([
                    ft.Text(c["name"], size=17, weight=ft.FontWeight.W_600),
                    ft.Text(f"Дата: {c['event_date']}", color=ft.Colors.BLUE_200, size=13),
                    ft.Text(c.get("location") or "", color=ft.Colors.GREY_400, size=13),
                    ft.Text(c.get("description") or "", color=ft.Colors.GREY_400, size=13),
                    ft.Row(row_controls, alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ])))
        page.update()

    return load
