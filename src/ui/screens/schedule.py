import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    show_snack,
    card,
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
        hint_text="Поиск по занятию, тренеру, залу или дате",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def manage_class(item):
        def delete():
            _, err = api_delete(f"{API_URL}/admin/classes/{item['id']}")
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Занятие удалено")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/classes/{item['id']}",
                {"is_cancelled": True},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Занятие архивировано")
            load()

        confirm_delete_or_archive(
            page,
            f"Вы уверены, что хотите удалить занятие «{item['class_name']}»?",
            delete,
            archive,
        )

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

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Расписание", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                item for item in records["items"]
                if matches_search(
                    search_field.value,
                    item.get("class_name"),
                    item.get("instructor_name"),
                    item.get("room"),
                    item.get("start_time"),
                    item.get("end_time"),
                    item.get("capacity"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет занятий."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for item in filtered_items:
                dt = item["start_time"].replace("T", " ")[:16]
                btn = ft.FilledButton("Записаться")
                btn.on_click = lambda e, c=item["id"], b=btn: book_class(e, c, b)
                title_controls = [
                    ft.Text(
                        item["class_name"],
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
                        tooltip="Удалить или архивировать занятие",
                        on_click=lambda e, row=item: manage_class(row),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(title_controls),
                    ft.Text(f"{dt}  ·  {item['room']}", color=ft.Colors.BLUE_200, size=13),
                    ft.Text(f"Тренер: {item['instructor_name']}", size=13),
                    ft.Row([
                        ft.Text(f"Мест: {item['capacity']}", color=ft.Colors.AMBER_300),
                        btn
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/classes")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
