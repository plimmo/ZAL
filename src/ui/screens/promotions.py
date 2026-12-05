import flet as ft
from src.ui.helpers import API_URL, admin_section_header, card, error_text, api_get


def build(page: ft.Page, view: ft.ListView, manage_cb=None):

    def load():
        view.controls.clear()
        view.controls.append(admin_section_header("Акции и скидки", manage_cb))
        data, err = api_get(f"{API_URL}/promotions")
        if err:
            view.controls.append(error_text(err))
        else:
            for p in data:
                if p.get("discount_percent"):
                    discount_str = f"−{p['discount_percent']}%"
                elif p.get("discount_fixed"):
                    discount_str = f"−{p['discount_fixed']} руб."
                else:
                    discount_str = "Специальное условие"
                view.controls.append(card(ft.Column([
                    ft.Row([
                        ft.Text(p["name"], size=16, weight=ft.FontWeight.W_600, expand=True),
                        ft.Text(discount_str, color=ft.Colors.GREEN_400,
                                size=15, weight=ft.FontWeight.BOLD)
                    ]),
                    ft.Text(p.get("description") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    return load
