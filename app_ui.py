import flet as ft
import requests

API_URL = "http://localhost:8000"

def main(page: ft.Page):
    page.title = "ZAL - Десктопная версия"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 500
    page.window.height = 700
    page.padding = 20

    # 1. Создаем контейнеры (экраны) для разных разделов
    memberships_view = ft.ListView(expand=True, spacing=15)
    schedule_view = ft.ListView(expand=True, spacing=15)
    profile_view = ft.ListView(expand=True, spacing=15)

    # 2. Главный контейнер, который будет отображаться на странице
    main_content = ft.Container(content=memberships_view, expand=True)

    # --- ЛОГИКА АБОНЕМЕНТОВ ---
    def buy_membership(e, membership_id):
        HARDCODED_USER_ID = 1 
        payload = {"user_id": HARDCODED_USER_ID, "membership_id": membership_id}
        try:
            res = requests.post(f"{API_URL}/purchase", json=payload)
            if res.status_code == 200:
                msg = f"Успешно: {res.json()['message']}"
                color = ft.Colors.GREEN_700
            else:
                msg = f"Ошибка: {res.json().get('detail')}"
                color = ft.Colors.RED_700
        except Exception as ex:
            msg = f"Ошибка связи: {ex}"
            color = ft.Colors.RED_700
            
        page.show_dialog(ft.SnackBar(ft.Text(msg), bgcolor=color))
        page.update()

    def load_memberships():
        memberships_view.controls.clear()
        memberships_view.controls.append(ft.Text("Доступные абонементы", size=24, weight=ft.FontWeight.BOLD))
        try:
            data = requests.get(f"{API_URL}/memberships").json()
            for item in data:
                memberships_view.controls.append(
                    ft.Card(
                        content=ft.Container(
                            padding=15,
                            content=ft.Column([
                                ft.Text(item['name'], size=20, weight=ft.FontWeight.W_600),
                                ft.Row([
                                    ft.Text(f"{item['price']} руб.", color=ft.Colors.GREEN_400, size=18),
                                    ft.Button("Купить", on_click=lambda e, m_id=item['id']: buy_membership(e, m_id))
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                            ])
                        )
                    )
                )
        except Exception as e:
            memberships_view.controls.append(ft.Text(f"Ошибка загрузки: {e}", color=ft.Colors.RED))

    # --- ЛОГИКА РАСПИСАНИЯ ---
    def book_class(e, class_id):
        HARDCODED_USER_ID = 1 
        payload = {
            "user_id": HARDCODED_USER_ID,
            "class_id": class_id
        }

        try:
            response = requests.post(f"{API_URL}/bookings", json=payload)
            if response.status_code == 200:
                data = response.json()
                message = f"Успешно: {data['message']}"
                bg_color = ft.Colors.GREEN_700
            else:
                error_data = response.json()
                message = f"Внимание: {error_data.get('detail', 'Ошибка записи')}"
                bg_color = ft.Colors.ORANGE_700
                
        except requests.exceptions.ConnectionError:
            message = "Ошибка: Бэкенд недоступен"
            bg_color = ft.Colors.RED_700
        except Exception as ex:
            message = f"Внутренняя ошибка: {ex}"
            bg_color = ft.Colors.RED_700

        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE),
                bgcolor=bg_color,
                duration=4000
            )
        )
        page.update()

    def load_schedule():
        schedule_view.controls.clear()
        schedule_view.controls.append(ft.Text("Расписание занятий", size=24, weight=ft.FontWeight.BOLD))
        try:
            data = requests.get(f"{API_URL}/classes").json()
            for item in data:
                start_time = item['start_time'].split('T')[1][:5] 
                
                schedule_view.controls.append(
                    ft.Card(
                        content=ft.Container(
                            padding=15,
                            content=ft.Column([
                                ft.Text(f"{item['class_name']} ({start_time})", size=20, weight=ft.FontWeight.W_600),
                                ft.Text(f"Тренер: {item['instructor_name']} | Зал: {item['room']}"),
                                ft.Row([
                                    ft.Text(f"Мест: {item['capacity']}", color=ft.Colors.BLUE_200),
                                    ft.Button("Записаться", on_click=lambda e, c_id=item['id']: book_class(e, c_id))
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                            ])
                        )
                    )
                )
        except Exception as e:
            schedule_view.controls.append(ft.Text(f"Ошибка загрузки: {e}", color=ft.Colors.RED))

    def cancel_class(e, class_id):
        HARDCODED_USER_ID = 1
        try:
            response = requests.delete(f"{API_URL}/users/{HARDCODED_USER_ID}/bookings/{class_id}")
            
            if response.status_code == 200:
                page.show_dialog(ft.SnackBar(ft.Text("Запись отменена"), bgcolor=ft.Colors.GREEN_700))
                load_profile() 
            else:
                error_data = response.json()
                page.show_dialog(ft.SnackBar(ft.Text(f"Ошибка: {error_data.get('detail')}"), bgcolor=ft.Colors.RED_700))
                
        except Exception as ex:
            page.show_dialog(ft.SnackBar(ft.Text(f"Ошибка связи: {ex}"), bgcolor=ft.Colors.RED_700))

        page.update()

    # --- ЛОГИКА ПРОФИЛЯ ---
    def load_profile():
        HARDCODED_USER_ID = 1
        profile_view.controls.clear()
        profile_view.controls.append(ft.Text("Личный кабинет", size=24, weight=ft.FontWeight.BOLD))

        try:
            res = requests.get(f"{API_URL}/users/{HARDCODED_USER_ID}/profile")
            if res.status_code == 200:
                data = res.json()
                
                # Блок абонемента
                profile_view.controls.append(ft.Text("Мой абонемент", size=18, weight=ft.FontWeight.W_600))
                if data["active_membership"]:
                    profile_view.controls.append(
                        ft.Card(
                            content=ft.Container(
                                padding=15,
                                content=ft.Column([
                                    ft.Text(data["active_membership"]["name"], size=20, color=ft.Colors.GREEN_400),
                                    ft.Text(f"Действителен до: {data['active_membership']['end_date']}")
                                ])
                            )
                        )
                    )
                else:
                    profile_view.controls.append(ft.Text("У вас нет активного абонемента.", color=ft.Colors.GREY_400))

                # Блок тренировок
                profile_view.controls.append(
                    ft.Container(ft.Text("Мои тренировки", size=18, weight=ft.FontWeight.W_600), margin=ft.Margin.only(top=20))
                )
                
                if not data["booked_classes"]:
                    profile_view.controls.append(ft.Text("Вы пока не записаны на занятия.", color=ft.Colors.GREY_400))
                else:
                    for item in data["booked_classes"]:
                        start_time = item['start_time'].split('T')[1][:5]
                        profile_view.controls.append(
                            ft.Card(
                                content=ft.Container(
                                    padding=15,
                                    content=ft.Column([
                                        ft.Text(f"{item['class_name']} ({start_time})", size=18, weight=ft.FontWeight.W_500),
                                        ft.Text(f"Тренер: {item['instructor_name']} | Зал: {item['room']}"),
                                        ft.Row([
                                            ft.Button(
                                                "Отменить запись", 
                                                color=ft.Colors.RED_400,
                                                on_click=lambda e, c_id=item['id']: cancel_class(e, c_id)
                                            )
                                        ], alignment=ft.MainAxisAlignment.END)
                                    ])
                                )
                            )
                        )
            else:
                profile_view.controls.append(ft.Text("Ошибка загрузки профиля", color=ft.Colors.RED))
                
        except Exception as e:
            profile_view.controls.append(ft.Text(f"Ошибка связи с сервером: {e}", color=ft.Colors.RED))

    # --- НАВИГАЦИЯ ---
    def on_nav_change(e):
        if e.control.selected_index == 0:
            main_content.content = memberships_view
            load_memberships()
        elif e.control.selected_index == 1:
            main_content.content = schedule_view
            load_schedule()
        elif e.control.selected_index == 2:
            main_content.content = profile_view
            load_profile()
        page.update()

    # 3. Настраиваем нижнее меню
    page.navigation_bar = ft.NavigationBar(
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.CREDIT_CARD, label="Тарифы"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Расписание"),
            ft.NavigationBarDestination(icon=ft.Icons.PERSON, label="Профиль")
        ],
        on_change=on_nav_change
    )

    # 4. Добавляем главный контейнер на страницу и грузим первый экран
    page.add(main_content)
    load_memberships()

ft.run(main)