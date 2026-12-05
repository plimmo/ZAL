import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    api_delete,
    api_get,
    api_patch,
    card,
    confirm_delete_or_archive,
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

    def manage_direction(direction):
        def delete():
            _, err = api_delete(f"{API_URL}/admin/directions/{direction['id']}")
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Направление удалено")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/directions/{direction['id']}",
                {"is_active": False},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Направление архивировано")
            load()

        confirm_delete_or_archive(
            page,
            f"Вы уверены, что хотите удалить направление «{direction['name']}»?",
            delete,
            archive,
        )

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Направления", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                direction for direction in records["items"]
                if matches_search(
                    search_field.value,
                    direction.get("name"),
                    direction.get("description"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет направлений."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for d in filtered_items:
                title_controls = [
                    ft.Text(
                        d["name"],
                        size=17,
                        weight=ft.FontWeight.W_600,
                        expand=True,
                    )
                ]
                user = current_user()
                if user and user.get("role") == "admin":
                    title_controls.append(ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=ft.Colors.RED_400,
                        tooltip="Удалить или архивировать направление",
                        on_click=lambda e, row=d: manage_direction(row),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(title_controls),
                    ft.Text(d.get("description") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/directions")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
