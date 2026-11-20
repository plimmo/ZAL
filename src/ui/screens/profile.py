import flet as ft
import requests
from src.ui.helpers import API_URL, HARDCODED_USER_ID, show_snack, section_title, card, error_text, api_get


def build(page: ft.Page, view: ft.ListView, open_wallet_cb):

    def cancel_class(e, class_id):
        try:
            r = requests.delete(f"{API_URL}/users/{HARDCODED_USER_ID}/bookings/{class_id}", timeout=5)
            if r.status_code == 200:
                load()
                show_snack(page, "Запись отменена")
            else:
                show_snack(page, r.json().get("detail", "Ошибка"), success=False)
        except Exception as ex:
            show_snack(page, str(ex), success=False)

    def cancel_membership(e):
        try:
            r = requests.delete(f"{API_URL}/users/{HARDCODED_USER_ID}/membership", timeout=5)
            if r.status_code == 200:
                data = r.json()
                refunded = data.get("refunded", 0)
                new_bal = data.get("new_balance", 0)
                load()
                show_snack(page, f"Абонементы отменены · Возврат: {refunded:,.2f} руб. · Баланс: {new_bal:,.2f} руб.")
            else:
                show_snack(page, r.json().get("detail", "Ошибка"), success=False)
        except Exception as ex:
            show_snack(page, str(ex), success=False)

    def load():
        view.controls.clear()
        view.controls.append(section_title("Личный кабинет"))

        bal_data, _ = api_get(f"{API_URL}/users/{HARDCODED_USER_ID}/balance")
        if bal_data:
            view.controls.append(ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, color=ft.Colors.AMBER_400, size=18),
                    ft.Text("Баланс:", size=14, color=ft.Colors.GREY_400),
                    ft.Text(f"{bal_data['amount']:,.2f} руб.",
                            size=16, weight=ft.FontWeight.W_600, color=ft.Colors.AMBER_400),
                    ft.TextButton("Пополнить", on_click=open_wallet_cb,
                                  style=ft.ButtonStyle(color=ft.Colors.BLUE_300)),
                ], spacing=8),
                margin=ft.Margin(0, 0, 0, 8)
            ))

        data, err = api_get(f"{API_URL}/users/{HARDCODED_USER_ID}/profile")
        if err:
            view.controls.append(error_text(err))
            page.update()
            return

        view.controls.append(ft.Text("Мои абонементы", size=16, weight=ft.FontWeight.W_600,
                                     color=ft.Colors.GREY_300))
        if data["active_memberships"]:
            for am in data["active_memberships"]:
                view.controls.append(card(ft.Column([
                    ft.Text(am["name"], size=18, color=ft.Colors.GREEN_400),
                    ft.Text(f"Действителен до: {str(am['end_date'])[:10]}"),
                    ft.Text(f"Скидка при покупке: {am['discount_applied']}%",
                            color=ft.Colors.AMBER_300, size=12),
                ])))
            view.controls.append(ft.Row([
                ft.OutlinedButton(
                    "Отменить все абонементы",
                    style=ft.ButtonStyle(color=ft.Colors.RED_400),
                    on_click=cancel_membership
                )
            ], alignment=ft.MainAxisAlignment.END))
        else:
            view.controls.append(ft.Text("Нет активного абонемента.", color=ft.Colors.GREY_500))

        view.controls.append(ft.Container(
            ft.Text("Мои тренировки", size=16, weight=ft.FontWeight.W_600, color=ft.Colors.GREY_300),
            margin=ft.Margin(0, 16, 0, 0)
        ))
        if not data["booked_classes"]:
            view.controls.append(ft.Text("Нет записей на занятия.", color=ft.Colors.GREY_500))
        else:
            for item in data["booked_classes"]:
                dt = item["start_time"].replace("T", " ")[:16]
                view.controls.append(card(ft.Column([
                    ft.Text(item["class_name"], size=17, weight=ft.FontWeight.W_500),
                    ft.Text(f"{dt}  ·  {item['room']}", size=13, color=ft.Colors.BLUE_200),
                    ft.Text(f"Тренер: {item['instructor_name']}", size=13),
                    ft.Row([
                        ft.OutlinedButton(
                            "Отменить",
                            style=ft.ButtonStyle(color=ft.Colors.RED_400),
                            on_click=lambda e, c=item["id"]: cancel_class(e, c)
                        )
                    ], alignment=ft.MainAxisAlignment.END)
                ])))
        page.update()

    return load
