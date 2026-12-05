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

    def book_class(e, class_id, btn: ft.FilledButton):
        btn.disabled = True
        btn.text = "..."
        page.update()
        payload = {"class_id": class_id}
        data, err = api_post(f"{API_URL}/bookings", payload)
        if err:
            show_snack(page, f"{err}", success=False)
        else:
            show_snack(page, data["message"])
        btn.disabled = False
        btn.text = "Записаться"
        page.update()

    def load():
        view.controls.clear()
        view.controls.append(admin_section_header("Расписание", manage_cb))
        data, err = api_get(f"{API_URL}/classes")
        if err:
            view.controls.append(error_text(err))
        else:
            for item in data:
                dt = item["start_time"].replace("T", " ")[:16]
                btn = ft.FilledButton("Записаться")
                btn.on_click = lambda e, c=item["id"], b=btn: book_class(e, c, b)
                view.controls.append(card(ft.Column([
                    ft.Text(item["class_name"], size=18, weight=ft.FontWeight.W_600),
                    ft.Text(f"{dt}  ·  {item['room']}", color=ft.Colors.BLUE_200, size=13),
                    ft.Text(f"Тренер: {item['instructor_name']}", size=13),
                    ft.Row([
                        ft.Text(f"Мест: {item['capacity']}", color=ft.Colors.AMBER_300),
                        btn
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ])))
        page.update()

    return load
