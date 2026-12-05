import flet as ft
from src.ui.helpers import (
    API_URL,
    api_delete,
    api_get,
    api_patch,
    api_post,
    card,
    confirm_delete_or_archive,
    current_user,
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
    text_f   = ft.TextField(label="Ваш отзыв", multiline=True, min_lines=3, max_lines=6)
    rating_d = ft.Dropdown(label="Оценка", width=140,
                           options=[ft.dropdown.Option(str(i), "⭐" * i) for i in range(1, 6)])

    def manage_review(review):
        def delete():
            _, err = api_delete(f"{API_URL}/admin/reviews/{review['id']}")
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Отзыв удалён")
            load()

        def archive():
            _, err = api_patch(
                f"{API_URL}/admin/reviews/{review['id']}",
                params={"action": "reject"},
            )
            if err:
                show_snack(page, err, success=False)
                return
            show_snack(page, "Отзыв архивирован")
            load()

        confirm_delete_or_archive(
            page,
            "Вы уверены, что хотите удалить этот отзыв?",
            delete,
            archive,
        )

    def submit(e):
        if not text_f.value:
            show_snack(page, "Напишите текст отзыва", success=False)
            return
        if not rating_d.value:
            show_snack(page, "Выберите оценку", success=False)
            return
        payload = {
            "text":        text_f.value,
            "rating":      int(rating_d.value)
        }
        data, err = api_post(f"{API_URL}/reviews", payload)
        if err:
            show_snack(page, f"Ошибка: {err}", success=False)
        else:
            show_snack(page, "Отзыв отправлен на модерацию")
            text_f.value = ""
            rating_d.value = None
            page.update()

    def render():
        view.controls.clear()
        view.controls.append(section_title("Отзывы"))
        view.controls.append(search_field)
        view.controls.append(card(ft.Column([
            ft.Text("Оставить отзыв", size=15, weight=ft.FontWeight.W_600),
            text_f,
            ft.Row([rating_d, ft.FilledButton("Отправить", on_click=submit)], spacing=12)
        ])))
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
                    else "Пока нет отзывов."
                )
                view.controls.append(ft.Text(message, color=ft.Colors.GREY_400))
            for r in filtered_items:
                stars = "⭐" * (r.get("rating") or 0)
                review_header = [
                    ft.Text(r.get("author_name") or "Аноним",
                            weight=ft.FontWeight.W_600, size=15, expand=True),
                    ft.Text(stars, size=14),
                ]
                user = current_user()
                if user and user.get("role") == "admin":
                    review_header.append(ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=ft.Colors.RED_400,
                        tooltip="Удалить или архивировать отзыв",
                        on_click=lambda e, row=r: manage_review(row),
                    ))
                view.controls.append(card(ft.Column([
                    ft.Row(review_header),
                    ft.Text(r["text"], color=ft.Colors.GREY_300, size=13),
                    ft.Text(str(r["created_at"])[:10], color=ft.Colors.GREY_600, size=11)
                ])))
        page.update()

    def load():
        data, err = api_get(f"{API_URL}/reviews")
        records["items"] = data or []
        records["error"] = err
        render()

    return load
