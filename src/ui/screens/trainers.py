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
        hint_text="Поиск по имени, специализации или описанию",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def manage_trainer(trainer):
        def delete():
            _, err = api_delete(f"{API_URL}/admin/trainers/{trainer['id']}")
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Тренер удалён")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/trainers/{trainer['id']}",
                {"is_active": False},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Тренер архивирован")
            load()

        confirm_delete_or_archive(
            page,
            f"Вы уверены, что хотите удалить профиль тренера "
            f"«{trainer['first_name']} {trainer['last_name']}»?",
            delete,
            archive,
        )

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Тренеры", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                trainer for trainer in records["items"]
                if matches_search(
                    search_field.value,
                    trainer.get("first_name"),
                    trainer.get("last_name"),
                    trainer.get("specialization"),
                    trainer.get("bio"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет тренеров."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for t in filtered_items:
                title_controls = [
                    ft.Text(
                        f"{t['first_name']} {t['last_name']}",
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
                        tooltip="Удалить или архивировать тренера",
                        on_click=lambda e, row=t: manage_trainer(row),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(title_controls),
                    ft.Text(t.get("specialization") or "", color=ft.Colors.AMBER_300, size=13),
                    ft.Text(t.get("bio") or "", color=ft.Colors.GREY_400, size=13),
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/trainers")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
