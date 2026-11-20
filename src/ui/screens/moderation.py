import flet as ft
import requests
from src.ui.helpers import API_URL, show_snack, section_title, card, error_text, api_get


def build(page: ft.Page, view: ft.ListView):

    def moderate(e, review_id: int, action: str, reload_cb):
        try:
            r = requests.patch(
                f"{API_URL}/admin/reviews/{review_id}",
                params={"action": action},
                timeout=5
            )
            if r.status_code == 200:
                label = "одобрен ✓" if action == "approve" else "отклонён ✗"
                show_snack(page, f"Отзыв {label}")
                reload_cb()
            else:
                show_snack(page, r.json().get("detail", "Ошибка"), success=False)
        except Exception as ex:
            show_snack(page, str(ex), success=False)

    def load():
        view.controls.clear()
        view.controls.append(section_title("Модерация отзывов"))
        data, err = api_get(f"{API_URL}/admin/reviews")
        if err:
            view.controls.append(error_text(err))
        elif not data:
            view.controls.append(ft.Text("Нет отзывов на модерации.", color=ft.Colors.GREY_500))
        else:
            for r in data:
                stars = "⭐" * (r.get("rating") or 0)
                view.controls.append(card(ft.Column([
                    ft.Row([
                        ft.Text(r.get("author_name") or "Аноним",
                                weight=ft.FontWeight.W_600, size=15, expand=True),
                        ft.Text(stars, size=14),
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

    return load
