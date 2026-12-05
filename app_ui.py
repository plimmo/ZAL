import asyncio

import flet as ft
from src.ui.helpers import (
    API_URL,
    api_get,
    api_post,
    clear_auth_session,
    current_user,
    set_auth_session,
    show_snack,
)
from src.ui.screens import (
    memberships, schedule, profile, trainers,
    directions, promotions, competitions, trial,
    reviews, notifications, moderation, support, wallet,
    admin_panel,
)

def main(page: ft.Page):
    page.title = "ZAL"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 520
    page.window.height = 760
    page.padding = 20

    root = ft.Column(expand=True)
    page.add(root)

    identifier = ft.TextField(
        label="Телефон или email",
        autofocus=True,
        on_submit=lambda e: login(),
    )
    password = ft.TextField(
        label="Пароль",
        password=True,
        can_reveal_password=True,
        on_submit=lambda e: login(),
    )
    first_name = ft.TextField(label="Имя")
    last_name = ft.TextField(label="Фамилия")
    phone_number = ft.TextField(label="Телефон (необязательно)")
    email = ft.TextField(label="Email (обязательно)", keyboard_type=ft.KeyboardType.EMAIL)
    recovery_email = ft.TextField(label="Email", keyboard_type=ft.KeyboardType.EMAIL)
    recovery_code = ft.TextField(
        label="Код из письма",
        keyboard_type=ft.KeyboardType.NUMBER,
        max_length=6,
    )
    recovery_password = ft.TextField(
        label="Новый пароль (не менее 10 символов)",
        password=True,
        can_reveal_password=True,
    )
    register_password = ft.TextField(
        label="Пароль (не менее 10 символов)",
        password=True,
        can_reveal_password=True,
    )
    auth_error = ft.Text(color=ft.Colors.RED_400)
    auth_form = ft.Column(expand=True, spacing=12)
    pending_recovery = [None]

    def show_login(message=""):
        page.appbar = None
        page.navigation_bar = None
        auth_error.color = ft.Colors.GREEN_400 if message else ft.Colors.RED_400
        auth_error.value = message
        auth_form.controls = [
            ft.Text("Вход в ZAL", size=24, weight=ft.FontWeight.BOLD),
            identifier,
            password,
            auth_error,
            ft.FilledButton("Войти", on_click=login),
            ft.TextButton("Забыли пароль или логин?", on_click=show_recovery),
            ft.TextButton("Создать аккаунт", on_click=show_register),
        ]
        root.controls = [ft.Row(
            [ft.Container(content=auth_form, width=420, padding=20)],
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )]
        page.update()

    def show_register(e=None):
        page.appbar = None
        page.navigation_bar = None
        auth_error.color = ft.Colors.RED_400
        auth_error.value = ""
        auth_form.controls = [
            ft.Text("Регистрация", size=24, weight=ft.FontWeight.BOLD),
            first_name,
            last_name,
            phone_number,
            email,
            register_password,
            auth_error,
            ft.FilledButton("Зарегистрироваться", on_click=register),
            ft.TextButton("Уже есть аккаунт? Войти", on_click=lambda e: show_login()),
        ]
        root.controls = [ft.Row(
            [ft.Container(content=auth_form, width=420, padding=20)],
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )]
        page.update()

    def accept_auth_response(data, err):
        if err:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = err
            page.update()
            return
        set_auth_session(data["access_token"], data["user"])
        auth_error.value = ""
        show_app()

    def login(e=None):
        if not (identifier.value or "").strip():
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Введите телефон или email."
            page.update()
            return
        if not (password.value or "").strip():
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Введите пароль."
            page.update()
            return

        data, err = api_post(
            f"{API_URL}/auth/login",
            {
                "identifier": identifier.value or "",
                "password": password.value or "",
            },
        )
        accept_auth_response(data, err)

    def show_recovery(e=None):
        page.appbar = None
        page.navigation_bar = None
        pending_recovery[0] = None
        recovery_code.value = ""
        recovery_password.value = ""
        auth_error.color = ft.Colors.RED_400
        auth_error.value = ""
        auth_form.controls = [
            ft.Text("Восстановление аккаунта", size=24, weight=ft.FontWeight.BOLD),
            ft.Text("Укажите email, привязанный к аккаунту."),
            recovery_email,
            auth_error,
            ft.FilledButton("Отправить письмо", on_click=request_recovery),
            ft.TextButton("Вернуться ко входу", on_click=lambda e: show_login()),
        ]
        root.controls = [ft.Row(
            [ft.Container(content=auth_form, width=420, padding=20)],
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )]
        page.update()

    def request_recovery(e=None):
        email_value = (recovery_email.value or "").strip()
        if not email_value:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Введите email."
            page.update()
            return
        data, err = api_post(
            f"{API_URL}/auth/recovery/request",
            {
                "email": email_value,
            },
        )
        if err:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = err
            page.update()
            return

        pending_recovery[0] = data["challenge_id"]
        auth_error.color = ft.Colors.GREEN_400
        auth_error.value = data["message"]
        auth_form.controls = [
            ft.Text("Восстановление аккаунта", size=24, weight=ft.FontWeight.BOLD),
            recovery_email,
            recovery_code,
            recovery_password,
            auth_error,
            ft.FilledButton("Сбросить пароль", on_click=confirm_recovery),
            ft.TextButton("Отправить письмо повторно", on_click=request_recovery),
            ft.TextButton("Вернуться ко входу", on_click=lambda e: show_login()),
        ]
        page.update()

    def confirm_recovery(e=None):
        challenge_id = pending_recovery[0]
        if not challenge_id:
            show_recovery()
            return
        code = (recovery_code.value or "").strip()
        new_password = recovery_password.value or ""
        if len(code) != 6 or not code.isdigit():
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Введите шестизначный код из письма."
            page.update()
            return
        if len(new_password) < 10:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Новый пароль должен содержать не менее 10 символов."
            page.update()
            return
        if len(new_password) > 128:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = "Новый пароль слишком длинный."
            page.update()
            return

        data, err = api_post(
            f"{API_URL}/auth/recovery/confirm",
            {
                "challenge_id": challenge_id,
                "code": code,
                "new_password": new_password,
            },
        )
        if err:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = err
            page.update()
            return

        identifier.value = data["login"]
        password.value = ""
        show_login(data["message"])

    def register(e=None):
        payload = {
            "first_name": first_name.value or "",
            "last_name": last_name.value or "",
            "phone_number": phone_number.value or "",
            "email": email.value or "",
            "password": register_password.value or "",
        }
        data, err = api_post(f"{API_URL}/auth/register", payload)
        if err:
            auth_error.color = ft.Colors.RED_400
            auth_error.value = err
            page.update()
            return
        identifier.value = email.value or ""
        show_login("Аккаунт создан. Теперь войдите.")

    # ── Контейнеры экранов ───────────────────────────────────
    memberships_view   = ft.ListView(expand=True, spacing=10)
    schedule_view      = ft.ListView(expand=True, spacing=10)
    profile_view       = ft.ListView(expand=True, spacing=10)
    trainers_view      = ft.ListView(expand=True, spacing=10)
    directions_view    = ft.ListView(expand=True, spacing=10)
    promotions_view    = ft.ListView(expand=True, spacing=10)
    competitions_view  = ft.ListView(expand=True, spacing=10)
    trial_view         = ft.ListView(expand=True, spacing=10)
    reviews_view       = ft.ListView(expand=True, spacing=10)
    notifications_view = ft.ListView(expand=True, spacing=10)
    moderation_view    = ft.ListView(expand=True, spacing=10)
    support_view      = ft.ListView(expand=True, spacing=10)
    wallet_view        = ft.ListView(expand=True, spacing=10)
    admin_view         = ft.ListView(expand=True, spacing=10)

    main_content = ft.Container(content=memberships_view, expand=True)
    selected_appbar_action = [None]
    notification_poll_generation = [0]
    seen_notification_ids = [set()]
    unread_notification_count = [0]

    async def poll_notifications(generation):
        initialized = False
        while (
            notification_poll_generation[0] == generation
            and current_user() is not None
        ):
            data, err = await asyncio.to_thread(
                api_get,
                f"{API_URL}/users/me/notifications",
            )
            if notification_poll_generation[0] != generation:
                return
            if not err:
                if initialized:
                    new_notifications = [
                        item for item in data
                        if item["id"] not in seen_notification_ids[0]
                    ]
                else:
                    new_notifications = [
                        item for item in data
                        if not item["is_read"]
                    ]
                seen_notification_ids[0].update(
                    item["id"] for item in data
                )
                unread_count = sum(not item["is_read"] for item in data)
                if unread_count != unread_notification_count[0]:
                    unread_notification_count[0] = unread_count
                    page.appbar = build_appbar()
                    page.update()
                if new_notifications:
                    show_snack(page, new_notifications[0]["message"])
                    if main_content.content is notifications_view:
                        load_notifications()
                initialized = True
            await asyncio.sleep(5)

    def start_notification_polling():
        notification_poll_generation[0] += 1
        seen_notification_ids[0] = set()
        page.run_task(
            poll_notifications,
            notification_poll_generation[0],
        )

    def select_appbar_action(action):
        selected_appbar_action[0] = action
        page.appbar = build_appbar()

    # ── Инициализация экранов ────────────────────────────────
    # wallet возвращает (load, do_topup) — do_topup нужен для on_keyboard_event
    load_wallet, do_topup = wallet.build(page, wallet_view)

    # open_wallet нужен profile как callback для кнопки «Пополнить»
    def open_wallet(e):
        _wallet_active[0] = True
        select_appbar_action("wallet")
        main_content.content = wallet_view
        load_wallet()
        page.update()

    def open_admin_section(section):
        def open_section(e=None):
            _wallet_active[0] = False
            select_appbar_action("admin")
            main_content.content = admin_view
            load_admin_panel(section)
            page.update()

        return open_section

    load_memberships  = memberships.build(
        page, memberships_view, manage_cb=open_admin_section("memberships")
    )
    load_schedule     = schedule.build(
        page, schedule_view, manage_cb=open_admin_section("classes")
    )
    load_profile      = profile.build(page, profile_view, open_wallet_cb=open_wallet)
    load_trainers     = trainers.build(
        page, trainers_view, manage_cb=open_admin_section("trainers")
    )
    load_directions   = directions.build(
        page, directions_view, manage_cb=open_admin_section("directions")
    )
    load_promotions   = promotions.build(
        page, promotions_view, manage_cb=open_admin_section("promotions")
    )
    load_competitions = competitions.build(
        page, competitions_view, manage_cb=open_admin_section("competitions")
    )
    load_trial        = trial.build(page, trial_view)
    load_reviews      = reviews.build(page, reviews_view)
    load_notifications = notifications.build(page, notifications_view)
    load_moderation   = moderation.build(page, moderation_view)
    load_admin_panel = admin_panel.build(page, admin_view)
    load_support = support.build(
        page,
        support_view,
        screen_is_active=lambda: main_content.content is support_view,
    )

    # ── Кошелёк: перехват Enter через on_keyboard_event ──────
    _wallet_active = [False]

    def _on_keyboard(e: ft.KeyboardEvent):
        if not _wallet_active[0]:
            return
        if e.key == "Enter" and not e.shift and not e.ctrl and not e.alt:
            do_topup(e)

    page.on_keyboard_event = _on_keyboard

    def _deactivate_wallet():
        _wallet_active[0] = False

    # ── Нижняя навигация ─────────────────────────────────────
    NAV_ITEMS = [
        ("Тарифы",     ft.Icons.CREDIT_CARD,    load_memberships,  memberships_view),
        ("Расписание", ft.Icons.CALENDAR_MONTH, load_schedule,     schedule_view),
        ("Тренеры",    ft.Icons.PEOPLE,         load_trainers,     trainers_view),
        ("Акции",      ft.Icons.LOCAL_OFFER,    load_promotions,   promotions_view),
        ("Профиль",    ft.Icons.PERSON,         load_profile,      profile_view),
    ]

    def on_nav_change(e):
        _deactivate_wallet()
        select_appbar_action(None)
        _, _, loader, view = NAV_ITEMS[e.control.selected_index]
        main_content.content = view
        loader()

    # ── AppBar ───────────────────────────────────────────────
    def open_directions(e):
        _deactivate_wallet()
        select_appbar_action("directions")
        main_content.content = directions_view
        load_directions()

    def open_competitions(e):
        _deactivate_wallet()
        select_appbar_action("competitions")
        main_content.content = competitions_view
        load_competitions()

    def open_trial(e):
        _deactivate_wallet()
        select_appbar_action("trial")
        main_content.content = trial_view
        load_trial()

    def open_reviews(e):
        _deactivate_wallet()
        select_appbar_action("reviews")
        main_content.content = reviews_view
        load_reviews()

    def open_notifications(e):
        _deactivate_wallet()
        select_appbar_action("notifications")
        main_content.content = notifications_view
        load_notifications()

    def open_support(e):
        _deactivate_wallet()
        select_appbar_action("support")
        main_content.content = support_view
        load_support()

    def open_moderation(e):
        _deactivate_wallet()
        select_appbar_action("moderation")
        main_content.content = moderation_view
        load_moderation()

    def open_admin_panel(e):
        _deactivate_wallet()
        select_appbar_action("admin")
        main_content.content = admin_view
        load_admin_panel()

    def build_appbar():
        def action_button(key, icon, tooltip, on_click, badge_count=0):
            selected = selected_appbar_action[0] == key
            badge_label = str(badge_count) if badge_count <= 99 else "99+"
            return ft.IconButton(
                icon=icon,
                tooltip=tooltip,
                on_click=on_click,
                selected=selected,
                icon_color=ft.Colors.WHITE if selected else ft.Colors.GREY_400,
                selected_icon_color=ft.Colors.WHITE,
                bgcolor=(
                    ft.Colors.with_opacity(0.1, ft.Colors.WHITE)
                    if selected else None
                ),
                style=ft.ButtonStyle(shape=ft.CircleBorder()),
                badge=(
                    ft.Badge(
                        label=badge_label,
                        bgcolor=ft.Colors.RED_500,
                        text_color=ft.Colors.WHITE,
                    )
                    if badge_count
                    else None
                ),
            )

        actions = [
            action_button("directions", ft.Icons.SPORTS_MARTIAL_ARTS, "Направления", open_directions),
            action_button("competitions", ft.Icons.EMOJI_EVENTS, "Соревнования", open_competitions),
            action_button("trial", ft.Icons.FITNESS_CENTER, "Пробное занятие", open_trial),
            action_button("reviews", ft.Icons.STAR_RATE, "Отзывы", open_reviews),
            action_button(
                "notifications",
                ft.Icons.NOTIFICATIONS_NONE,
                "Уведомления",
                open_notifications,
                badge_count=unread_notification_count[0],
            ),
        ]
        user = current_user()
        if user and user.get("role") in {"client", "admin"}:
            actions.append(action_button(
                "support",
                ft.Icons.SUPPORT_AGENT,
                "Поддержка",
                open_support,
            ))
        actions.append(action_button(
            "wallet",
            ft.Icons.ACCOUNT_BALANCE_WALLET,
            "Кошелёк",
            open_wallet,
        ))
        if user and user["role"] == "admin":
            actions.append(action_button(
                "moderation",
                ft.Icons.ADMIN_PANEL_SETTINGS,
                "Модерация отзывов",
                open_moderation,
            ))
            actions.append(action_button(
                "admin",
                ft.Icons.SETTINGS,
                "Управление залом",
                open_admin_panel,
            ))
        actions.append(ft.IconButton(
            ft.Icons.LOGOUT,
            tooltip="Выйти",
            on_click=logout,
        ))
        return ft.AppBar(
            title=ft.Text("ZAL", size=20, weight=ft.FontWeight.BOLD),
            bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.WHITE),
            actions=actions,
        )

    def logout(e=None):
        notification_poll_generation[0] += 1
        clear_auth_session()
        password.value = ""
        register_password.value = ""
        show_login()

    def show_app():
        select_appbar_action(None)
        page.appbar = build_appbar()
        page.navigation_bar = navigation_bar
        root.controls = [main_content]
        main_content.content = memberships_view
        load_memberships()
        page.update()
        start_notification_polling()

    navigation_bar = ft.NavigationBar(
        destinations=[
            ft.NavigationBarDestination(icon=item[1], label=item[0])
            for item in NAV_ITEMS
        ],
        on_change=on_nav_change
    )
    show_login()


if __name__ == "__main__":
    ft.run(main)