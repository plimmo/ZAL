import flet as ft
from src.ui.helpers import API_URL, HARDCODED_USER_ID, show_snack, section_title, card, error_text, api_get, api_post


def build(page: ft.Page, view: ft.ListView):
    text_f   = ft.TextField(label="Ваш отзыв", multiline=True, min_lines=3, max_lines=6)
    rating_d = ft.Dropdown(label="Оценка", width=140,
                           options=[ft.dropdown.Option(str(i), "⭐" * i) for i in range(1, 6)])
    author_f = ft.TextField(label="Ваше имя (если без аккаунта)", expand=True)

    def submit(e):
        if not text_f.value:
            show_snack(page, "Напишите текст отзыва", success=False)
            return
        if not rating_d.value:
            show_snack(page, "Выберите оценку", success=False)
            return
        payload = {
            "user_id":     HARDCODED_USER_ID,
            "author_name": author_f.value or None,
            "text":        text_f.value,
            "rating":      int(rating_d.value)
        }
        data, err = api_post(f"{API_URL}/reviews", payload)
        if err:
            show_snack(page, f"Ошибка: {err}", success=False)
        else:
            show_snack(page, "Отзыв отправлен на модерацию")
            text_f.value = ""
            author_f.value = ""
            rating_d.value = None
            page.update()

    def load():
        view.controls.clear()
        view.controls.append(section_title("Отзывы"))
        view.controls.append(card(ft.Column([
            ft.Text("Оставить отзыв", size=15, weight=ft.FontWeight.W_600),
            author_f, text_f,
            ft.Row([rating_d, ft.FilledButton("Отправить", on_click=submit)], spacing=12)
        ])))
        data, err = api_get(f"{API_URL}/reviews")
        if err:
            view.controls.append(error_text(err))
        else:
            for r in data:
                stars = "⭐" * (r.get("rating") or 0)
                view.controls.append(card(ft.Column([
                    ft.Row([
                        ft.Text(r.get("author_name") or "Аноним",
                                weight=ft.FontWeight.W_600, size=15, expand=True),
                        ft.Text(stars, size=14)
                    ]),
                    ft.Text(r["text"], color=ft.Colors.GREY_300, size=13),
                    ft.Text(str(r["created_at"])[:10], color=ft.Colors.GREY_600, size=11)
                ])))
        page.update()

    return load
