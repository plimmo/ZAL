import flet as ft
from src.ui.helpers import (
    API_URL,
    api_delete,
    api_get,
    api_patch,
    card,
    error_text,
    matches_search,
    section_title,
    show_snack,
)


def build(page: ft.Page, view: ft.ListView):
    records = {"items": [], "error": None}
    search_field = ft.TextField(
        hint_text="Поиск по автору или тексту отзыва",
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render(),
    )

    def moderate(e, review_id: int, action: str, reload_cb):
        _, err = api_patch(
            f"{API_URL}/admin/reviews/{review_id}",
            params={"action": action},
        )
        if err:
            show_snack(page, err, success=False)
            return
        label = "одобрен ✓" if action == "approve" else "отклонён ✗"
        show_snack(page, f"Отзыв {label}")
        reload_cb()

    def remove_review(review_id: int):
        _, err = api_delete(f"{API_URL}/admin/reviews/{review_id}")
        if err:
            page.pop_dialog()
            show_snack(page, err, success=False)
            return
        page.pop_dialog()
        show_snack(page, "Отзыв удалён")
        load()

    def archive_review(review_id: int):
        _, err = api_patch(
            f"{API_URL}/admin/reviews/{review_id}",
            params={"action": "reject"},
        )
        if err:
            page.pop_dialog()
            show_snack(page, err, success=False)
            return
        page.pop_dialog()
        show_snack(page, "Отзыв отклонён и убран из очереди")
        load()

    def confirm_review_removal(review_id: int):
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Удаление отзыва"),
            content=ft.Text("Вы уверены, что хотите удалить этот отзыв?"),
            actions=[
                ft.TextButton(
                    "Да",
                    on_click=lambda e, rid=review_id: remove_review(rid),
                ),
                ft.TextButton(
                    "Нет",
                    on_click=lambda e: (page.pop_dialog(), page.update()),
                ),
                ft.TextButton(
                    "Архивировать",
                    on_click=lambda e, rid=review_id: archive_review(rid),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def render():
        view.controls.clear()
        view.controls.append(section_title("Модерация отзывов"))
        view.controls.append(search_field)
        if records["error"]:
            view.controls.append(error_text(records["error"]))
        else:
            filtered_items = [
                review for review in records["items"]
                if matches_search(
                    search_field.value,
                    review.get("author_name"),
                    review.get("text"),
                    review.get("created_at"),
                    review.get("rating"),
                )
            ]
            if not filtered_items:
                message = (
                    "Ничего не найдено."
                    if (search_field.value or "").strip()
                    else "Нет отзывов на модерации."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_500))
            for r in filtered_items:
                stars = "⭐" * (r.get("rating") or 0)
                view.controls.append(card(ft.Column([
                    ft.Row([
                        ft.Text(r.get("author_name") or "Аноним",
                                weight=ft.FontWeight.W_600, size=15, expand=True),
                        ft.Text(stars, size=14),
                        ft.IconButton(
                            icon=ft.Icons.CLOSE,
                            icon_color=ft.Colors.RED_400,
                            tooltip="Удалить или отклонить отзыв",
                            on_click=lambda e, rid=r["id"]: confirm_review_removal(rid),
                        ),
                    ]),
                    ft.Text(r["text"], color=ft.Colors.GREY_300, size=13),
                    ft.Text(str(r["created_at"])[:16], color=ft.Colors.GREY_600, size=11),
                    ft.Row([
                        ft.FilledButton(
                            "✓ Принять",
                            style=ft.ButtonStyle(bgcolor=ft.Colors.GREEN_700),
                            on_click=lambda e, rid=r["id"]: moderate(e, rid, "approve", load)
                        ),
                        ft.OutlinedButton(
                            "✗ Отклонить",
                            style=ft.ButtonStyle(color=ft.Colors.RED_400),
                            on_click=lambda e, rid=r["id"]: moderate(e, rid, "reject", load)
                        ),
                    ], spacing=10)
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/admin/reviews")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
