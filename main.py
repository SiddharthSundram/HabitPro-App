import os
import hashlib
from datetime import date, timedelta
from kivy.app import App
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.graphics import Color, RoundedRectangle
from kivy.clock import Clock
from kivy.properties import StringProperty, BooleanProperty

# Imports from your project structure
from database.models import HabitDatabase
from utils.streak_calc import calculate_streak

# Load UI from the ui folder
Builder.load_file(os.path.join('ui', 'habitpro.kv'))

db = HabitDatabase()

class EditPopup(Popup):
    habit_name = StringProperty("")
    temp_category = StringProperty("")
    
    def __init__(self, habit_id, current_name, current_cat, refresh_callback, **kwargs):
        super().__init__(**kwargs)
        self.habit_id = habit_id
        self.habit_name = current_name
        self.temp_category = current_cat
        self.refresh_callback = refresh_callback

    def save_edit(self, new_name):
        if new_name.strip():
            db.update_habit(self.habit_id, new_name, self.temp_category)
            self.refresh_callback()
            self.dismiss()

class LoginScreen(Screen):
    def do_login(self, username, password):
        user_id = db.verify_user(username, password)
        if user_id:
            App.get_running_app().user_id = user_id
            self.manager.current = 'dashboard'
            self.ids.user_input.text = ""
            self.ids.pass_input.text = ""
        else:
            self.ids.user_input.text = ""
            self.ids.user_input.hint_text = "Invalid Credentials!"

class SignupScreen(Screen):
    def do_signup(self, fullname, email, username, password):
        if not all([fullname, email, username, password]):
            self.ids.user_input.hint_text = "All fields required!"
            return
        # Updated to pass email instead of mobile
        if db.register_user(fullname, email, username, password):
            self.manager.current = 'login'
        else:
            self.ids.user_input.text = ""
            self.ids.user_input.hint_text = "Email/Username Taken!"

class DashboardScreen(Screen):
    def on_enter(self):
        Clock.schedule_once(lambda dt: self.refresh_habits())

    def refresh_habits(self, query=""):
        container = self.ids.get('habit_container')
        if not container: return
        container.clear_widgets()
        
        today_str = date.today().isoformat()
        user_id = App.get_running_app().user_id
        all_habits = db.get_all_habits(user_id)

        sorted_habits = sorted(all_habits, key=lambda h: today_str in db.get_logs_for_habit(h[0]))

        for habit in sorted_habits:
            h_id, name, category = habit[0], habit[2], habit[3]
            if query and query.lower() not in name.lower() and query.lower() not in category.lower():
                continue

            logs = db.get_logs_for_habit(h_id)
            streak = calculate_streak(logs)
            is_done = today_str in logs

            card_wrapper = RelativeLayout(size_hint_y=None, height='110dp')
            card_content = BoxLayout(padding=15, spacing=15)
            bg_color = (0.05, 0.35, 0.2, 1) if is_done else (0.12, 0.12, 0.14, 1)
            
            with card_content.canvas.before:
                Color(*bg_color)
                card_content.bg_rect = RoundedRectangle(pos=card_content.pos, size=card_content.size, radius=[15,])
            
            card_content.bind(pos=self.update_rect, size=self.update_rect)
            card_content.is_done = is_done 

            info_layout = BoxLayout(orientation='vertical', size_hint_x=0.6)
            lbl_name = Label(text=f"[b]{name.upper()}[/b]", markup=True, halign='left', font_size='18sp')
            lbl_meta = Label(text=f"[color=888888]{category}[/color]  •  [color=00E5FF]{streak} Day Streak[/color]",
                             markup=True, halign='left', font_size='13sp')
            
            info_layout.bind(size=lambda instance, value: [setattr(child, 'text_size', (instance.width, None)) for child in instance.children])
            info_layout.add_widget(lbl_name)
            info_layout.add_widget(lbl_meta)
            card_content.add_widget(info_layout)

            actions = BoxLayout(spacing=10, size_hint_x=0.4)
            if not is_done:
                btn_done = Button(text="DONE", background_color=(0, 0.9, 0.4, 1), background_normal='')
                btn_done.bind(on_release=lambda x, id=h_id: self.mark_done(id))
                actions.add_widget(btn_done)
            else:
                actions.add_widget(Label(text="[color=00E5FF][b]COMPLETED[/b][/color]", markup=True, font_size='11sp'))

            btn_del = Button(text="X", size_hint_x=0.4, background_color=(1, 0.3, 0.3, 0.2), background_normal='')
            btn_del.bind(on_release=lambda x, id=h_id: self.confirm_delete(id))
            actions.add_widget(btn_del)
            card_content.add_widget(actions)

            edit_overlay = Button(size_hint=(0.6, 1), pos_hint={'x': 0, 'y': 0}, background_normal='', background_color=(0, 0, 0, 0))
            edit_overlay.bind(on_release=lambda x, id=h_id, n=name, c=category: self.open_edit(id, n, c))

            card_wrapper.add_widget(card_content)
            card_wrapper.add_widget(edit_overlay)
            container.add_widget(card_wrapper)

    def open_edit(self, h_id, name, cat):
        popup = EditPopup(h_id, name, cat, lambda: self.refresh_habits(self.ids.search_input.text))
        popup.open()

    def update_rect(self, instance, value):
        instance.canvas.before.clear()
        with instance.canvas.before:
            bg = (0.05, 0.35, 0.2, 1) if getattr(instance, 'is_done', False) else (0.12, 0.12, 0.14, 1)
            Color(*bg)
            RoundedRectangle(pos=instance.pos, size=instance.size, radius=[15,])

    def confirm_delete(self, habit_id):
        db.delete_habit(habit_id)
        self.refresh_habits(self.ids.search_input.text)

    def mark_done(self, habit_id):
        db.mark_complete(habit_id)
        self.refresh_habits(self.ids.search_input.text)

class ProfileScreen(Screen):
    is_editing = BooleanProperty(False)
    
    def on_enter(self):
        self.is_editing = False
        self.load_data()

    def load_data(self):
        user_id = App.get_running_app().user_id
        data = db.get_user_details(user_id)
        if data:
            self.ids.p_name.text = data[0] or ""
            self.ids.p_email.text = data[1] or "" # Updated to email
            self.ids.p_user.text = data[2] or ""

    def toggle_edit(self):
        if self.is_editing:
            user_id = App.get_running_app().user_id
            # Passes email to the update method
            if db.update_full_profile(user_id, self.ids.p_name.text, 
                                     self.ids.p_email.text, self.ids.p_user.text):
                self.is_editing = False
        else:
            self.is_editing = True

    def do_logout(self):
        App.get_running_app().user_id = None
        self.manager.current = 'login'

class AddHabitScreen(Screen):
    selected_category = StringProperty("General")
    def select_category(self, cat): self.selected_category = cat

    def save_habit(self, name):
        if name.strip():
            user_id = App.get_running_app().user_id
            db.add_habit(user_id, name, category=self.selected_category)
            self.manager.current = 'dashboard'
            self.ids.habit_input.text = ""

class StatsScreen(Screen):
    def on_enter(self): self.render_stats()

    def render_stats(self):
        area = self.ids.get('graph_area')
        if not area: return
        area.clear_widgets()
        user_id = App.get_running_app().user_id
        habits = db.get_all_habits(user_id)
        if not habits:
            area.add_widget(Label(text="No activity data found yet."))
            return

        for habit in habits:
            h_id, name = habit[0], habit[2]
            area.add_widget(Label(text=f"[b]{name}[/b]", markup=True, size_hint_y=None, height='40dp'))
            logs = db.get_logs_for_habit(h_id)
            row = BoxLayout(size_hint_y=None, height='50dp', spacing=8)
            for i in range(6, -1, -1):
                day_obj = (date.today() - timedelta(days=i))
                is_done = day_obj.isoformat() in logs
                color = (0, 0.9, 0.4, 1) if is_done else (0.2, 0.2, 0.2, 1)
                day_btn = Button(text=day_obj.strftime("%a\n%d"), background_color=color, background_normal='', font_size='11sp')
                row.add_widget(day_btn)
            area.add_widget(row)

class HabitManager(ScreenManager):
    pass

class HabitProApp(App):
    user_id = None
    def build(self):
        return HabitManager()

if __name__ == '__main__':
    HabitProApp().run()