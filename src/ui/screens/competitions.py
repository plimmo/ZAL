import flet as ft
from src.ui.helpers import (
    API_URL,
    admin_section_header,
    show_snack,
    card,
    api_delete,
    error_text,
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
        hint_text="Поиск по названию, месту или дате",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def manage_competition(competition):
        def delete():
            _, err = api_delete(
                f"{API_URL}/admin/competitions/{competition['id']}"
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Соревнование удалено")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/competitions/{competition['id']}",
                {"is_active": False},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Соревнование архивировано")
            load()

        confirm_delete_or_archive(
            page,
            f"Вы уверены, что хотите удалить соревнование "
            f"«{competition['name']}»?",
            delete,
            archive,
        )

    def register_competition(e, competition_id):
        payload = {"competition_id": competition_id}
        data, err = api_post(f"{API_URL}/competitions/register", payload)
        if err:
            show_snack(page, f"{err}", success=False)
        else:
            show_snack(page, data["message"])

    def render():
        view.controls.clear()
        view.controls.append(admin_section_header("Соревнования", manage_cb))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                competition for competition in records["items"]
                if matches_search(
                    search_field.value,
                    competition.get("name"),
                    competition.get("event_date"),
                    competition.get("location"),
                    competition.get("description"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Пока нет соревнований."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for c in filtered_items:
                status_text = "Регистрация открыта" if c["is_open"] else "Регистрация закрыта"
                status_color = ft.Colors.GREEN_400 if c["is_open"] else ft.Colors.GREY_500
                row_controls = [ft.Text(status_text, color=status_color, size=12)]
                if c["is_open"]:
                    row_controls.append(ft.FilledButton(
                        "Участвовать",
                        on_click=lambda e, cid=c["id"]: register_competition(e, cid)
                    ))
                title_controls = [
                    ft.Text(
                        c["name"],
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
                        tooltip="Удалить или архивировать соревнование",
                        on_click=lambda e, row=c: manage_competition(row),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(title_controls),
                    ft.Text(f"Дата: {c['event_date']}", color=ft.Colors.BLUE_200, size=13),
                    ft.Text(c.get("location") or "", color=ft.Colors.GREY_400, size=13),
                    ft.Text(c.get("description") or "", color=ft.Colors.GREY_400, size=13),
                    ft.Row(row_controls, alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/competitions")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
