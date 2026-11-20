import flet as ft
from src.ui.screens import (
    memberships, schedule, profile, trainers,
    directions, promotions, competitions, trial,
    reviews, notifications, moderation, wallet,
)

def main(page: ft.Page):
    page.title = "ZAL"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 520
    page.window.height = 760
    page.padding = 20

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
    wallet_view        = ft.ListView(expand=True, spacing=10)

    main_content = ft.Container(content=memberships_view, expand=True)

    # ── Инициализация экранов ────────────────────────────────
    # wallet возвращает (load, do_topup) — do_topup нужен для on_keyboard_event
    load_wallet, do_topup = wallet.build(page, wallet_view)

    # open_wallet нужен profile как callback для кнопки «Пополнить»
    def open_wallet(e):
        _wallet_active[0] = True
        main_content.content = wallet_view
        load_wallet()
        page.update()

    load_memberships  = memberships.build(page, memberships_view)
    load_schedule     = schedule.build(page, schedule_view)
    load_profile      = profile.build(page, profile_view, open_wallet_cb=open_wallet)
    load_trainers     = trainers.build(page, trainers_view)
    load_directions   = directions.build(page, directions_view)
    load_promotions   = promotions.build(page, promotions_view)
    load_competitions = competitions.build(page, competitions_view)
    load_trial        = trial.build(page, trial_view)
    load_reviews      = reviews.build(page, reviews_view)
    load_notifications = notifications.build(page, notifications_view)
    load_moderation   = moderation.build(page, moderation_view)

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
        _, _, loader, view = NAV_ITEMS[e.control.selected_index]
        main_content.content = view
        loader()

    # ── AppBar ───────────────────────────────────────────────
    def open_directions(e):
        _deactivate_wallet()
        main_content.content = directions_view
        load_directions()

    def open_competitions(e):
        _deactivate_wallet()
        main_content.content = competitions_view
        load_competitions()

    def open_trial(e):
        _deactivate_wallet()
        main_content.content = trial_view
        load_trial()

    def open_reviews(e):
        _deactivate_wallet()
        main_content.content = reviews_view
        load_reviews()

    def open_notifications(e):
        _deactivate_wallet()
        main_content.content = notifications_view
        load_notifications()

    def open_moderation(e):
        _deactivate_wallet()
        main_content.content = moderation_view
        load_moderation()

    page.appbar = ft.AppBar(
        title=ft.Text("ZAL", size=20, weight=ft.FontWeight.BOLD),
        bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.WHITE),
        actions=[
            ft.IconButton(ft.Icons.SPORTS_MARTIAL_ARTS,      tooltip="Направления",        on_click=open_directions),
            ft.IconButton(ft.Icons.EMOJI_EVENTS,             tooltip="Соревнования",        on_click=open_competitions),
            ft.IconButton(ft.Icons.FITNESS_CENTER,           tooltip="Пробное занятие",     on_click=open_trial),
            ft.IconButton(ft.Icons.STAR_RATE,                tooltip="Отзывы",              on_click=open_reviews),
            ft.IconButton(ft.Icons.NOTIFICATIONS_NONE,       tooltip="Уведомления",         on_click=open_notifications),
            ft.IconButton(ft.Icons.ADMIN_PANEL_SETTINGS,     tooltip="Модерация отзывов",   on_click=open_moderation),
            ft.IconButton(ft.Icons.ACCOUNT_BALANCE_WALLET,   tooltip="Кошелёк",             on_click=open_wallet),
        ]
    )

    page.navigation_bar = ft.NavigationBar(
        destinations=[
            ft.NavigationBarDestination(icon=item[1], label=item[0])
            for item in NAV_ITEMS
        ],
        on_change=on_nav_change
    )

    page.add(main_content)
    load_memberships()


ft.run(main)
