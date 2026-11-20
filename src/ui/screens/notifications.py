import flet as ft
import requests
from src.ui.helpers import API_URL, HARDCODED_USER_ID, show_snack, section_title, error_text, api_get

NOTIF_ICONS = {
    "membership_expiry": (ft.Icons.CREDIT_CARD_OFF,  ft.Colors.RED_400),
    "booking_reminder":  (ft.Icons.ALARM,            ft.Colors.BLUE_300),
    "promo":             (ft.Icons.LOCAL_OFFER,       ft.Colors.AMBER_400),
    "system":            (ft.Icons.INFO_OUTLINE,      ft.Colors.GREY_400),
}


def build(page: ft.Page, view: ft.ListView):

    def mark_read(e, notif_id, reload_cb):
        try:
            requests.patch(f"{API_URL}/notifications/{notif_id}/read", timeout=5)
            reload_cb()
        except Exception as ex:
            show_snack(page, str(ex), success=False)

    def load():
        view.controls.clear()
        view.controls.append(section_title("Уведомления"))
        data, err = api_get(f"{API_URL}/users/{HARDCODED_USER_ID}/notifications")
        if err:
            view.controls.append(error_text(err))
        else:
            if not data:
                view.controls.append(ft.Text("Нет уведомлений.", color=ft.Colors.GREY_500))
            for n in data:
                icon, icon_color = NOTIF_ICONS.get(
                    n["type"], (ft.Icons.NOTIFICATIONS_NONE, ft.Colors.GREY_400)
                )
                bg = ft.Colors.with_opacity(0.06, ft.Colors.WHITE) if not n["is_read"] else None
                read_btn = []
                if not n["is_read"]:
                    read_btn = [ft.IconButton(
                        ft.Icons.DONE, icon_color=ft.Colors.GREEN_400,
                        tooltip="Отметить прочитанным",
                        on_click=lambda e, nid=n["id"]: mark_read(e, nid, load)
                    )]
                view.controls.append(ft.Card(content=ft.Container(
                    bgcolor=bg, padding=14,
                    content=ft.Row([
                        ft.Icon(icon, color=icon_color, size=28),
                        ft.Column([
                            ft.Text(n["message"], size=13,
                                    color=ft.Colors.WHITE if not n["is_read"] else ft.Colors.GREY_400,
                                    expand=True),
                            ft.Text(str(n["created_at"])[:16], size=11, color=ft.Colors.GREY_600)
                        ], expand=True, spacing=4),
                    ] + read_btn, spacing=12)
                )))
        page.update()

    return load
