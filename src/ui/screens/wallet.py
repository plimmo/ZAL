import flet as ft
from src.ui.helpers import (
    API_URL,
    show_snack,
    section_title,
    card,
    error_text,
    api_get,
    api_post,
    current_user,
)

QUICK_AMOUNTS = [1000, 2000, 3500, 5000, 10000]

TX_ICONS = {
    "topup":    (ft.Icons.ADD_CIRCLE_OUTLINE, ft.Colors.GREEN_400,  "+"),
    "purchase": (ft.Icons.SHOPPING_CART,      ft.Colors.RED_400,    "−"),
    "refund":   (ft.Icons.REPLAY,             ft.Colors.AMBER_400,  "+"),
}


def build(page: ft.Page, view: ft.ListView):
    balance_text = ft.Text("", size=28, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400)
    topup_result = ft.Text("", size=13)
    topup_amount = ft.TextField(
        label="Сумма пополнения (руб.)",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_input_action=ft.TextInputAction.NEXT,
        width=260,
        autofocus=False
    )

    def do_topup(e, amount=None):
        user = current_user()
        if not user or user["role"] != "admin":
            show_snack(page, "Самостоятельное пополнение пока не подключено", success=False)
            return
        val = amount if amount is not None else topup_amount.value
        # Пустое поле — тихий выход без сообщения об ошибке
        if val is None or str(val).strip() == "":
            return
        try:
            val = float(str(val).replace(",", ".").strip())
        except (ValueError, TypeError):
            show_snack(page, "Введите корректную сумму", success=False)
            return
        payload = {"amount": val}
        data, err = api_post(
            f"{API_URL}/admin/users/{user['id']}/balance/topup",
            payload,
        )
        if err:
            show_snack(page, f"Ошибка: {err}", success=False)
        else:
            topup_result.value = f"✓ {data['message']}"
            topup_result.color = ft.Colors.GREEN_400
            topup_amount.value = ""
            balance_text.value = f"{data['new_balance']:,.2f} руб."
            balance_text.update()
            topup_result.update()
            topup_amount.update()
            topup_amount.focus()

    topup_amount.on_submit = do_topup

    def load():
        view.controls.clear()
        view.controls.append(section_title("Кошелёк"))

        bal_data, err = api_get(f"{API_URL}/users/me/balance")
        if err:
            view.controls.append(error_text(err))
            page.update()
            return

        balance_text.value = f"{bal_data['amount']:,.2f} руб."
        view.controls.append(card(ft.Column([
            ft.Text("Текущий баланс", size=14, color=ft.Colors.GREY_400),
            balance_text,
            ft.Text(f"Обновлён: {str(bal_data['updated_at'])[:16]}", size=11, color=ft.Colors.GREY_600),
        ], spacing=6)))

        user = current_user()
        if user and user["role"] == "admin":
            view.controls.append(ft.Text("Корректировка баланса", size=16, weight=ft.FontWeight.W_600,
                                         color=ft.Colors.GREY_300))
            view.controls.append(card(ft.Column([
                ft.Row([
                    ft.OutlinedButton(f"{a:,} ₽", on_click=lambda e, a=a: do_topup(e, a))
                    for a in QUICK_AMOUNTS
                ], wrap=True, spacing=8),
                ft.Row([topup_amount, ft.FilledButton("Зачислить", on_click=do_topup)], spacing=10),
                topup_result,
            ], spacing=12)))
        else:
            view.controls.append(ft.Text(
                "Пополнение через платёжный сервис пока недоступно.",
                color=ft.Colors.GREY_500,
            ))

        view.controls.append(ft.Text("История операций", size=16, weight=ft.FontWeight.W_600,
                                     color=ft.Colors.GREY_300))
        tx_data, tx_err = api_get(f"{API_URL}/users/me/balance/transactions")
        if tx_err:
            view.controls.append(error_text(tx_err))
        elif not tx_data:
            view.controls.append(ft.Text("Операций пока нет.", color=ft.Colors.GREY_500))
        else:
            for tx in tx_data:
                icon, color, sign = TX_ICONS.get(tx["type"], (ft.Icons.SWAP_HORIZ, ft.Colors.GREY_400, ""))
                view.controls.append(ft.Card(content=ft.Container(
                    padding=12,
                    content=ft.Row([
                        ft.Icon(icon, color=color, size=24),
                        ft.Column([
                            ft.Text(tx.get("description") or tx["type"], size=13, expand=True),
                            ft.Text(str(tx["created_at"])[:16], size=11, color=ft.Colors.GREY_600),
                        ], expand=True, spacing=2),
                        ft.Text(f"{sign}{tx['amount']:,.2f} ₽", size=15,
                                weight=ft.FontWeight.W_600, color=color),
                    ], spacing=12)
                )))
        page.update()

    return load, do_topup
