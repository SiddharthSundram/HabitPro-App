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
        if db.register_user(fullname, email, username, password):
            self.manager.current = 'login'
        else:
            self.ids.user_input.text = ""
            self.ids.user_input.hint_text = "Email/Username Taken!"

class DashboardScreen(Screen):
    active_category = StringProperty("All")

    def on_enter(self):
        Clock.schedule_once(lambda dt: self.refresh_habits())

    def filter_by_category(self, cat):
        self.active_category = cat
        self.refresh_habits(self.ids.search_input.text)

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
            matches_search = query.lower() in name.lower() or query.lower() in category.lower()
            matches_cat_filter = (self.active_category == "All") or (category == self.active_category)

            if matches_search and matches_cat_filter:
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
            self.ids.p_email.text = data[1] or ""
            self.ids.p_user.text = data[2] or ""

    def toggle_edit(self):
        if self.is_editing:
            user_id = App.get_running_app().user_id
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
    current_mode = StringProperty("Daily")

    def on_enter(self):
        self.render_stats()

    def set_mode(self, mode):
        self.current_mode = mode
        self.render_stats()

    def render_stats(self):
        area = self.ids.get('graph_area')
        if not area: return
        area.clear_widgets()
        
        user_id = App.get_running_app().user_id
        habits = db.get_all_habits(user_id)
        
        if not habits:
            area.add_widget(Label(text="No activity found.", color=(0.5, 0.5, 0.5, 1)))
            return

        for habit in habits:
            h_id, name, created_at_str = habit[0], habit[2], habit[4]
            logs = db.get_logs_for_habit(h_id)
            
            # Header for each habit
            area.add_widget(Label(text=f"[b]{name.upper()}[/b]", markup=True, size_hint_y=None, height='30dp'))
            
            if self.current_mode == "Daily":
                row = BoxLayout(size_hint_y=None, height='50dp', spacing=5)
                for i in range(6, -1, -1):
                    day_obj = (date.today() - timedelta(days=i))
                    is_done = day_obj.isoformat() in logs
                    color = (0, 0.9, 0.4, 1) if is_done else (0.2, 0.2, 0.2, 1)
                    row.add_widget(Button(text=day_obj.strftime("%a"), background_color=color, font_size='10sp'))
                area.add_widget(row)

            else:
                # Calculate percentages for non-daily modes
                if self.current_mode == "Monthly":
                    days_range, label = 30, "Last 30 Days"
                elif self.current_mode == "Yearly":
                    days_range, label = 365, "Last Year"
                else: # All Time
                    created_date = date.fromisoformat(created_at_str)
                    days_range = (date.today() - created_date).days + 1
                    label = "Total Performance"

                period_dates = [(date.today() - timedelta(days=i)).isoformat() for i in range(days_range)]
                done_count = len([d for d in logs if d in period_dates])
                percentage = (done_count / days_range) if days_range > 0 else 0
                
                # Progress Bar Widget
                progress_container = BoxLayout(orientation='vertical', size_hint_y=None, height='45dp', spacing=2)
                
                # Dynamic drawing using a Canvas-backed Label or Widget
                bar_bg = BoxLayout(size_hint_y=None, height='15dp')
                with bar_bg.canvas.before:
                    Color(0.15, 0.15, 0.17, 1)
                    RoundedRectangle(pos=bar_bg.pos, size=bar_bg.size, radius=[5,])
                    Color(0, 0.9, 1, 1) # Neon Cyan
                    RoundedRectangle(pos=bar_bg.pos, size=(bar_bg.width * percentage, bar_bg.height), radius=[5,])
                
                # Bind position/size for the canvas
                bar_bg.bind(pos=lambda ins, pos: self._update_bar(ins, percentage), 
                            size=lambda ins, size: self._update_bar(ins, percentage))

                progress_container.add_widget(bar_bg)
                progress_container.add_widget(Label(text=f"{label}: {int(percentage*100)}% ({done_count} days)", font_size='11sp', color=(0.7,0.7,0.7,1)))
                area.add_widget(progress_container)

    def _update_bar(self, instance, percentage):
        instance.canvas.before.clear()
        with instance.canvas.before:
            Color(0.15, 0.15, 0.17, 1)
            RoundedRectangle(pos=instance.pos, size=instance.size, radius=[5,])
            Color(0, 0.9, 1, 1)
            RoundedRectangle(pos=instance.pos, size=(instance.width * percentage, instance.height), radius=[5,])

class HabitManager(ScreenManager):
    pass

class HabitProApp(App):
    user_id = None
    def build(self):
        return HabitManager()

if __name__ == '__main__':
    HabitProApp().run()