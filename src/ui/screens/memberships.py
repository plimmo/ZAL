import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    show_snack,
    error_text,
    api_delete,
    api_get,
    api_patch,
    api_post,
    confirm_delete_or_archive,
    current_user,
    matches_search,
)


def build(page: ft.Page, view: ft.ListView, manage_cb=None):
    records = {"items": [], "error": None}
    search_field = ft.TextField(
        hint_text="Поиск по названию и описанию",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def manage_membership(item):
        def delete():
            _, err = api_delete(f"{API_URL}/admin/memberships/{item['id']}")
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Абонемент удалён")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/memberships/{item['id']}",
                {"is_active": False},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Абонемент архивирован")
            load()

        confirm_delete_or_archive(
            page,
            f"Вы уверены, что хотите удалить абонемент «{item['name']}»?",
            delete,
            archive,
        )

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

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Абонементы", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                item for item in records["items"]
                if matches_search(
                    search_field.value,
                    item.get("name"),
                    item.get("description"),
                    item.get("price"),
                    item.get("duration_days"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет абонементов."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for item in filtered_items:
                buy_btn = ft.FilledButton("Купить")
                buy_btn.on_click = lambda e, m=item["id"], b=buy_btn: buy_membership(e, m, b)
                title_controls = [
                    ft.Text(
                        item["name"],
                        size=18,
                        weight=ft.FontWeight.W_600,
                        expand=True,
                    )
                ]
                user = current_user()
                if user and user.get("role") == "admin":
                    title_controls.append(ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=ft.Colors.RED_400,
                        tooltip="Удалить или архивировать абонемент",
                        on_click=lambda e, row=item: manage_membership(row),
                    ))
                view.controls.append(ft.Card(
                    content=ft.Container(padding=15, content=ft.Column([
                        ft.Row(title_controls),
                        ft.Text(item.get("description") or "", color=ft.Colors.GREY_400, size=13),
                        ft.Row([
                            ft.Text(f"{item['price']} руб. · {item['duration_days']} дн.",
                                    color=ft.Colors.GREEN_400, size=16),
                            buy_btn
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                    ]))
                ))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/memberships")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
