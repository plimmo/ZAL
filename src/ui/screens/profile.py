import flet as ft
from src.ui.helpers import (
    API_URL,
    show_snack,
    section_title,
    card,
    error_text,
    api_get,
    api_delete,
)


def build(page: ft.Page, view: ft.ListView, open_wallet_cb):

    def cancel_class(e, class_id):
        _, err = api_delete(f"{API_URL}/users/me/bookings/{class_id}")
        if err:
            show_snack(page, err, success=False)
            return
        load()
        show_snack(page, "Запись отменена")

    def cancel_membership(e, user_membership_id):
        data, err = api_delete(f"{API_URL}/memberships/{user_membership_id}")
        if err:
            show_snack(page, err, success=False)
            return
        load()
        show_snack(
            page,
            f"Абонемент отменён · Возврат: {data['refunded']:,.2f} руб. · "
            f"Баланс: {data['new_balance']:,.2f} руб.",
        )

    def load():
        view.controls.clear()
        view.controls.append(section_title("Личный кабинет"))
        user, user_err = api_get(f"{API_URL}/auth/me")
        if user_err:
            view.controls.append(error_text(user_err))
            page.update()
            return
        role_label = {
            "admin": "Администратор",
            "trainer": "Тренер",
        }.get(user.get("role"), "Пользователь")
        view.controls.append(ft.Text(
            f"Статус: {role_label}",
            color=ft.Colors.AMBER_300,
            size=15,
        ))

        bal_data, balance_err = api_get(f"{API_URL}/users/me/balance")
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
        elif balance_err:
            view.controls.append(error_text(balance_err))

        data, err = api_get(f"{API_URL}/users/me/profile")
        if err:
            view.controls.append(error_text(err))
            page.update()
            return

        view.controls.append(ft.Text(
            f"Посещено тренировок: {data['attended_count']}",
            color=ft.Colors.AMBER_300,
            size=15,
        ))
        view.controls.append(ft.Text("Мои абонементы", size=16, weight=ft.FontWeight.W_600,
                                     color=ft.Colors.GREY_300))
        if data["active_memberships"]:
            for am in data["active_memberships"]:
                if am["visit_limit"] is None:
                    usage_text = "Посещения: безлимит"
                else:
                    usage_text = (
                        f"Посещения: {am['visits_used']} из {am['visit_limit']} · "
                        f"осталось {am['visits_remaining']}"
                    )
                view.controls.append(card(ft.Column([
                    ft.Text(am["name"], size=18, color=ft.Colors.GREEN_400),
                    ft.Text(f"Действителен до: {str(am['end_date'])[:10]}"),
                    ft.Text(usage_text, color=ft.Colors.GREY_300, size=13),
                    ft.Text(f"Скидка при покупке: {am['discount_applied']}%",
                            color=ft.Colors.AMBER_300, size=12),
                    ft.OutlinedButton(
                        "Отменить абонемент",
                        style=ft.ButtonStyle(color=ft.Colors.RED_400),
                        on_click=lambda e, mid=am["user_membership_id"]: cancel_membership(e, mid),
                    ),
                ])))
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
