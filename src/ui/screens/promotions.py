import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    api_delete,
    api_get,
    api_patch,
    card,
    current_user,
    error_text,
    matches_search,
    show_snack,
)


def build(page: ft.Page, view: ft.ListView, manage_cb=None):
    records = {"items": [], "error": None}
    search_field = ft.TextField(
        hint_text="Поиск по названию и описанию",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def close_delete_dialog(e=None):
        page.pop_dialog()
        page.update()

    def delete_promotion(e, promotion):
        page.pop_dialog()
        _, err = api_delete(f"{API_URL}/admin/promotions/{promotion['id']}")
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Акция удалена")
        load()

    def archive_promotion(e, promotion):
        page.pop_dialog()
        _, err = api_patch(
            f"{API_URL}/admin/promotions/{promotion['id']}",
            {"is_active": False},
        )
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Акция архивирована")
        load()

    def confirm_delete(promotion):
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Удаление акции"),
            content=ft.Text(
                f"Вы уверены, что хотите удалить акцию «{promotion['name']}»?"
            ),
            actions=[
                ft.TextButton(
                    "Да",
                    on_click=lambda e, item=promotion: delete_promotion(e, item),
                ),
                ft.TextButton("Нет", on_click=close_delete_dialog),
                ft.TextButton(
                    "Архивировать",
                    on_click=lambda e, item=promotion: archive_promotion(e, item),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Акции и скидки", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                promotion for promotion in records["items"]
                if matches_search(
                    search_field.value,
                    promotion.get("name"),
                    promotion.get("description"),
                    promotion.get("discount_percent"),
                    promotion.get("discount_fixed"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет акций."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for p in filtered_items:
                if p.get("discount_percent"):
                    discount_str = f"−{p['discount_percent']}%"
                elif p.get("discount_fixed"):
                    discount_str = f"−{p['discount_fixed']} руб."
                else:
                    discount_str = "Специальное условие"
                header_controls = [
                    ft.Text(p["name"], size=16, weight=ft.FontWeight.W_600, expand=True),
                    ft.Text(discount_str, color=ft.Colors.GREEN_400,
                            size=15, weight=ft.FontWeight.BOLD),
                ]
                user = current_user()
                if user and user.get("role") == "admin":
                    header_controls.append(ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=ft.Colors.RED_400,
                        tooltip="Удалить или архивировать акцию",
                        on_click=lambda e, item=p: confirm_delete(item),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(header_controls),
                    ft.Text(p.get("description") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/promotions")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
