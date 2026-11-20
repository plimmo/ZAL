import flet as ft
from src.ui.helpers import API_URL, section_title, card, error_text, api_get


def build(page: ft.Page, view: ft.ListView):

    def load():
        view.controls.clear()
        view.controls.append(section_title("Направления"))
        data, err = api_get(f"{API_URL}/directions")
        if err:
            view.controls.append(error_text(err))
        else:
            for d in data:
                view.controls.append(card(ft.Column([
                    ft.Text(d["name"], size=17, weight=ft.FontWeight.W_600),
                    ft.Text(d.get("description") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    return load
