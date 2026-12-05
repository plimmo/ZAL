import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    show_snack,
    error_text,
    api_get,
    api_post,
)


def build(page: ft.Page, view: ft.ListView, manage_cb=None):

    def buy_membership(e, membership_id, btn: ft.FilledButton):
        btn.disabled = True
        btn.text = "..."
        page.update()
        payload = {"membership_id": membership_id}
        data, err = api_post(f"{API_URL}/purchase", payload)
        if err:
            show_snack(page, f"Ошибка: {err}", success=False)
        else:
            show_snack(page, f"Оформлен до {data['end_date'][:10]} · {data['final_price']} руб.")
        btn.disabled = False
        btn.text = "Купить"
        page.update()

    def load():
        view.controls.clear()
        view.controls.append(admin_section_header("Абонементы", manage_cb))
        data, err = api_get(f"{API_URL}/memberships")
        if err:
            view.controls.append(error_text(err))
        else:
            for item in data:
                buy_btn = ft.FilledButton("Купить")
                buy_btn.on_click = lambda e, m=item["id"], b=buy_btn: buy_membership(e, m, b)
                view.controls.append(ft.Card(
                    content=ft.Container(padding=15, content=ft.Column([
                        ft.Text(item["name"], size=18, weight=ft.FontWeight.W_600),
                        ft.Text(item.get("description") or "", color=ft.Colors.GREY_400, size=13),
                        ft.Row([
                            ft.Text(f"{item['price']} руб. · {item['duration_days']} дн.",
                                    color=ft.Colors.GREEN_400, size=16),
                            buy_btn
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                    ]))
                ))
        page.update()

    return load
