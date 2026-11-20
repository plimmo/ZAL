import flet as ft
from src.ui.helpers import API_URL, section_title, card, error_text, api_get


def build(page: ft.Page, view: ft.ListView):

    def load():
        view.controls.clear()
        view.controls.append(section_title("Тренеры"))
        data, err = api_get(f"{API_URL}/trainers")
        if err:
            view.controls.append(error_text(err))
        else:
            for t in data:
                view.controls.append(card(ft.Column([
                    ft.Text(f"{t['first_name']} {t['last_name']}", size=18, weight=ft.FontWeight.W_600),
                    ft.Text(t.get("specialization") or "", color=ft.Colors.AMBER_300, size=13),
                    ft.Text(t.get("bio") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    return load
