import sqlite3
import hashlib
from datetime import date

class HabitDatabase:
    def __init__(self, db_name="habitpro.db"):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        # 1. Updated User Table: Replaced mobile with UNIQUE email
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS users 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, 
             fullname TEXT,
             email TEXT UNIQUE NOT NULL, 
             username TEXT UNIQUE NOT NULL, 
             password TEXT NOT NULL)''')
        
        # 2. Habit Table
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS habits 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, 
             user_id INTEGER,
             name TEXT NOT NULL, 
             category TEXT DEFAULT 'General',
             created_at DATE,
             FOREIGN KEY(user_id) REFERENCES users(id))''')
        
        # 3. Habit Logs
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS habit_logs 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, 
             habit_id INTEGER, 
             completion_date DATE,
             FOREIGN KEY(habit_id) REFERENCES habits(id))''')
        self.conn.commit()

    # --- Authentication Methods ---

    def register_user(self, fullname, email, username, password):
        """Hashes password and stores new user with unique email and username."""
        hashed_pw = hashlib.sha256(password.encode()).hexdigest()
        try:
            self.cursor.execute("INSERT INTO users (fullname, email, username, password) VALUES (?, ?, ?, ?)", 
                                (fullname, email, username, hashed_pw))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            # This triggers if either email or username already exists
            return False 

    def verify_user(self, username, password):
        hashed_pw = hashlib.sha256(password.encode()).hexdigest()
        self.cursor.execute("SELECT id FROM users WHERE username = ? AND password = ?", 
                            (username, hashed_pw))
        result = self.cursor.fetchone()
        return result[0] if result else None

    # --- Profile Management ---

    def get_user_details(self, user_id):
        """Fetches full name, email, and username for the profile screen."""
        self.cursor.execute("SELECT fullname, email, username FROM users WHERE id = ?", (user_id,))
        return self.cursor.fetchone()

    def update_full_profile(self, user_id, fullname, email, username):
        """Updates profile details. Returns False if email/username is taken."""
        try:
            self.cursor.execute("UPDATE users SET fullname = ?, email = ?, username = ? WHERE id = ?", 
                                (fullname, email, username, user_id))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False 

    # --- Habit Methods ---

    def add_habit(self, user_id, name, category='General'):
        self.cursor.execute("INSERT INTO habits (user_id, name, category, created_at) VALUES (?, ?, ?, ?)", 
                            (user_id, name, category, date.today().isoformat()))
        self.conn.commit()

    def get_all_habits(self, user_id):
        self.cursor.execute("SELECT * FROM habits WHERE user_id = ?", (user_id,))
        return self.cursor.fetchall()

    def update_habit(self, habit_id, new_name, new_category):
        self.cursor.execute("UPDATE habits SET name = ?, category = ? WHERE id = ?", 
                            (new_name, new_category, habit_id))
        self.conn.commit()

    def mark_complete(self, habit_id):
        today = date.today().isoformat()
        self.cursor.execute("SELECT id FROM habit_logs WHERE habit_id = ? AND completion_date = ?", 
                            (habit_id, today))
        if not self.cursor.fetchone():
            self.cursor.execute("INSERT INTO habit_logs (habit_id, completion_date) VALUES (?, ?)", 
                                (habit_id, today))
            self.conn.commit()
            
    def get_logs_for_habit(self, habit_id):
        self.cursor.execute("SELECT completion_date FROM habit_logs WHERE habit_id = ? ORDER BY completion_date DESC", 
                            (habit_id,))
        return [row[0] for row in self.cursor.fetchall()]
    
    def delete_habit(self, habit_id):
        self.cursor.execute("DELETE FROM habit_logs WHERE habit_id = ?", (habit_id,))
        self.cursor.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        self.conn.commit()