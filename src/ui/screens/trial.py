import flet as ft
from src.ui.helpers import API_URL, show_snack, section_title, error_text, api_get, api_post


def build(page: ft.Page, view: ft.ListView):
    name_f   = ft.TextField(label="Имя *", expand=True)
    last_f   = ft.TextField(label="Фамилия")
    phone_f  = ft.TextField(label="Телефон *", expand=True)
    email_f  = ft.TextField(label="Email")
    date_f   = ft.TextField(label="Желаемая дата (ГГГГ-ММ-ДД)")
    result_t = ft.Text("", color=ft.Colors.GREEN_400)
    dir_dd   = ft.Dropdown(label="Направление", width=320)

    def submit(e):
        if not name_f.value or not phone_f.value:
            show_snack(page, "Заполните имя и телефон", success=False)
            return
        payload = {
            "first_name":   name_f.value,
            "last_name":    last_f.value or None,
            "phone_number": phone_f.value,
            "email":        email_f.value or None,
            "direction_id": int(dir_dd.value) if dir_dd.value else None,
            "desired_date": date_f.value or None
        }
        data, err = api_post(f"{API_URL}/trial", payload)
        if err:
            show_snack(page, f"Ошибка: {err}", success=False)
        else:
            result_t.value = "✓ Заявка принята! Мы свяжемся с вами."
            for f in [name_f, last_f, phone_f, email_f, date_f]:
                f.value = ""
            dir_dd.value = None
            page.update()

    def load():
        view.controls.clear()
        view.controls.append(section_title("Пробное занятие"))
        view.controls.append(ft.Text("Стоимость: 300 руб.", size=16,
                                     color=ft.Colors.GREEN_400, weight=ft.FontWeight.W_600))
        view.controls.append(ft.Text("Только по предварительной записи",
                                     color=ft.Colors.GREY_400, size=13))
        dirs, _ = api_get(f"{API_URL}/directions")
        dir_dd.options = []
        if dirs:
            for d in dirs:
                dir_dd.options.append(ft.dropdown.Option(key=str(d["id"]), text=d["name"]))
        view.controls.append(ft.Column([
            ft.Row([name_f, phone_f]),
            ft.Row([last_f, email_f]),
            dir_dd, date_f,
            ft.FilledButton("Отправить заявку", on_click=submit, width=300),
            result_t
        ], spacing=12))
        page.update()

    return load
