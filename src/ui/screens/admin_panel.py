import flet as ft
from src.ui.helpers import (
    API_URL,
    api_get,
    api_patch,
    api_post,
    card,
    error_text,
    section_title,
    show_snack,
)

SECTIONS = {
    "users": "Пользователи",
    "trainers": "Тренеры",
    "classes": "Расписание",
    "memberships": "Абонементы",
    "directions": "Направления",
    "promotions": "Акции",
    "competitions": "Соревнования",
    "trial": "Пробные занятия",
}

FIELD_SPECS = {
    "trainers": [
        ("first_name", "Имя", "required_text"),
        ("last_name", "Фамилия", "required_text"),
        ("specialization", "Специализация", "text"),
        ("bio", "Описание", "text"),
        ("photo_url", "Ссылка на фото", "text"),
        ("user_id", "ID пользователя", "optional_int"),
    ],
    "classes": [
        ("class_name", "Занятие", "required_text"),
        ("instructor_name", "Имя инструктора", "text"),
        ("trainer_id", "ID тренера", "optional_int"),
        ("direction_id", "ID направления", "optional_int"),
        ("start_time", "Начало (ГГГГ-ММ-ДДTЧЧ:ММ)", "required_text"),
        ("end_time", "Окончание (ГГГГ-ММ-ДДTЧЧ:ММ)", "required_text"),
        ("capacity", "Вместимость", "int"),
        ("room", "Зал", "required_text"),
    ],
    "memberships": [
        ("name", "Название", "required_text"),
        ("description", "Описание", "text"),
        ("duration_days", "Срок, дней", "int"),
        ("price", "Цена", "float"),
        ("direction_id", "ID направления", "optional_int"),
        ("visit_limit", "Лимит посещений", "optional_int"),
    ],
    "directions": [
        ("name", "Название", "required_text"),
        ("description", "Описание", "text"),
        ("icon", "Иконка", "text"),
        ("color", "Цвет", "text"),
    ],
    "promotions": [
        ("name", "Название", "required_text"),
        ("description", "Описание", "text"),
        ("discount_percent", "Скидка, %", "optional_float"),
        ("discount_fixed", "Скидка, руб.", "optional_float"),
        ("promo_type", "Тип акции", "required_text"),
        ("valid_from", "Начало (ГГГГ-ММ-ДД)", "optional_date"),
        ("valid_until", "Окончание (ГГГГ-ММ-ДД)", "optional_date"),
    ],
    "competitions": [
        ("name", "Название", "required_text"),
        ("description", "Описание", "text"),
        ("direction_id", "ID направления", "optional_int"),
        ("event_date", "Дата (ГГГГ-ММ-ДД)", "required_text"),
        ("location", "Место проведения", "text"),
    ],
}


def build(page: ft.Page, view: ft.ListView):
    section_picker = ft.Dropdown(
        label="Раздел управления",
        value="users",
        options=[
            ft.dropdown.Option(key=key, text=label)
            for key, label in SECTIONS.items()
        ],
        on_select=lambda e: load(e.control.value),
    )
    active_section = ["users"]

    def field_value(kind, value):
        text = (value if value is not None else "")
        if kind == "text":
            return text
        if kind == "required_text":
            if not str(text).strip():
                raise ValueError("Заполните обязательные поля")
            return str(text).strip()
        if kind == "optional_int":
            return int(text) if str(text).strip() else None
        if kind == "int":
            return int(text)
        if kind == "optional_float":
            return float(text) if str(text).strip() else None
        if kind == "float":
            return float(text)
        if kind == "optional_date":
            return str(text).strip() or None
        return str(text).strip() or None

    def form_fields(section, item=None):
        controls = {}
        for key, label, kind in FIELD_SPECS.get(section, []):
            current = item.get(key) if item else None
            if current is not None and key in {"start_time", "end_time"}:
                current = str(current).replace("Z", "")
            if current is not None and key in {"valid_from", "valid_until", "event_date"}:
                current = str(current)[:10]
            controls[key] = ft.TextField(
                label=label,
                value="" if current is None else str(current),
                dense=True,
            )
        return controls

    def build_payload(section, controls):
        payload = {}
        for key, _, kind in FIELD_SPECS.get(section, []):
            payload[key] = field_value(kind, controls[key].value)
        return payload

    def save_item(section, item_id, controls):
        try:
            payload = build_payload(section, controls)
        except ValueError as ex:
            show_snack(page, str(ex), success=False)
            return
        data, err = api_patch(f"{API_URL}/admin/{section}/{item_id}", payload)
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Изменения сохранены")
        load(section)

    def create_item(section, controls):
        try:
            payload = build_payload(section, controls)
        except ValueError as ex:
            show_snack(page, str(ex), success=False)
            return
        data, err = api_post(f"{API_URL}/admin/{section}", payload)
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Запись создана")
        load(section)

    def change_boolean(section, item, key, value):
        _, err = api_patch(
            f"{API_URL}/admin/{section}/{item['id']}",
            {key: value},
        )
        if err:
            show_snack(page, err, success=False)
            return
        load(section)

    def change_user_role(user, role):
        _, err = api_patch(
            f"{API_URL}/admin/users/{user['id']}/role",
            {"role": role},
        )
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Роль обновлена")
        load("users")

    def toggle_user_block(user):
        blocked = not user["is_blocked"]
        _, err = api_patch(
            f"{API_URL}/admin/users/{user['id']}/block",
            {"blocked": blocked, "reason": "Заблокировано администратором" if blocked else None},
        )
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Пользователь заблокирован" if blocked else "Блокировка снята")
        load("users")

    def update_trial_status(request_id, status):
        _, err = api_patch(
            f"{API_URL}/admin/trial/{request_id}",
            {"status": status},
        )
        if err:
            show_snack(page, err, success=False)
            return
        show_snack(page, "Статус заявки обновлён")
        load("trial")

    def render_status_actions(section, item):
        if section == "users":
            actions = []
            if item["role"] != "admin":
                actions.extend([
                    ft.OutlinedButton(
                        "Назначить пользователем",
                        on_click=lambda e, row=item: change_user_role(row, "client"),
                    ),
                    ft.OutlinedButton(
                        "Назначить тренером",
                        on_click=lambda e, row=item: change_user_role(row, "trainer"),
                    ),
                    ft.OutlinedButton(
                        "Разблокировать" if item["is_blocked"] else "Заблокировать",
                        on_click=lambda e, row=item: toggle_user_block(row),
                        style=ft.ButtonStyle(
                            color=ft.Colors.GREEN_400 if item["is_blocked"] else ft.Colors.RED_400,
                        ),
                    ),
                ])
            return actions
        if section == "trial":
            return [
                ft.OutlinedButton(
                    status,
                    on_click=lambda e, rid=item["id"], next_status=status:
                        update_trial_status(rid, next_status),
                )
                for status in ("PENDING", "CONFIRMED", "COMPLETED", "CANCELLED")
            ]
        if section == "classes":
            cancelled = item.get("is_cancelled", False)
            return [ft.OutlinedButton(
                "Восстановить" if cancelled else "Отменить занятие",
                on_click=lambda e, row=item: change_boolean(
                    section, row, "is_cancelled", not row.get("is_cancelled", False)
                ),
            )]
        status_keys = {
            "trainers": ("is_active", "Вернуть в штат", "Уволить"),
            "memberships": ("is_active", "Включить тариф", "Архивировать тариф"),
            "directions": ("is_active", "Включить направление", "Архивировать направление"),
            "promotions": ("is_active", "Включить акцию", "Архивировать акцию"),
            "competitions": ("is_open", "Открыть регистрацию", "Закрыть регистрацию"),
        }
        if section in status_keys:
            key, enabled_label, disabled_label = status_keys[section]
            enabled = bool(item.get(key))
            actions = [ft.OutlinedButton(
                disabled_label if enabled else enabled_label,
                on_click=lambda e, row=item, field=key:
                    change_boolean(section, row, field, not bool(row.get(field))),
            )]
            if section == "competitions":
                archived = not item.get("is_active", True)
                actions.append(ft.OutlinedButton(
                    "Восстановить соревнование" if archived else "Архивировать соревнование",
                    on_click=lambda e, row=item:
                        change_boolean("competitions", row, "is_active", not row.get("is_active", True)),
                ))
            return actions
        return []

    def render_record(section, item):
        if section == "users":
            content = ft.Column([
                ft.Text(
                    f"{item['first_name']} {item['last_name']} · {item['role']}",
                    weight=ft.FontWeight.W_600,
                ),
                ft.Text(f"Email: {item.get('email') or 'не указан'}"),
                ft.Text(f"Телефон: {item['phone_number']}"),
                ft.Text(f"Статус: {'заблокирован' if item['is_blocked'] else 'активен'}"),
                ft.Row(render_status_actions(section, item), wrap=True),
            ])
        elif section == "trial":
            content = ft.Column([
                ft.Text(
                    f"{item['first_name']} {item.get('last_name') or ''}".strip(),
                    weight=ft.FontWeight.W_600,
                ),
                ft.Text(f"Телефон: {item['phone_number']} · Статус: {item['status']}"),
                ft.Text(f"Дата: {item.get('desired_date') or 'не указана'}"),
                ft.Row(render_status_actions(section, item), wrap=True),
            ])
        else:
            controls = form_fields(section, item)
            content = ft.Column([
                ft.Text(
                    item.get("name")
                    or item.get("class_name")
                    or f"Тренер #{item['id']}",
                    weight=ft.FontWeight.W_600,
                ),
                *controls.values(),
                ft.Row([
                    ft.FilledButton(
                        "Сохранить",
                        on_click=lambda e, s=section, rid=item["id"], c=controls:
                            save_item(s, rid, c),
                    ),
                    *render_status_actions(section, item),
                ], wrap=True),
            ])
        return card(content)

    def load(section=None):
        if section:
            active_section[0] = section
        section = active_section[0]
        if section not in SECTIONS:
            section = "users"
            active_section[0] = section
        section_picker.value = section
        view.controls.clear()
        view.controls.extend([
            section_title("Панель администратора"),
            section_picker,
        ])
        data, err = api_get(f"{API_URL}/admin/{section}")
        if err:
            view.controls.append(error_text(err))
            page.update()
            return

        specs = FIELD_SPECS.get(section)
        if specs:
            controls = form_fields(section)
            view.controls.append(card(ft.Column([
                ft.Text("Добавить запись", weight=ft.FontWeight.W_600),
                *controls.values(),
                ft.FilledButton(
                    "Добавить",
                    on_click=lambda e, s=section, c=controls: create_item(s, c),
                ),
            ])))

        if not data:
            view.controls.append(ft.Text("Записей пока нет.", color=ft.Colors.GREY_500))
        else:
            view.controls.extend(render_record(section, item) for item in data)
        page.update()

    return load
