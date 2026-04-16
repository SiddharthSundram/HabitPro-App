import sqlite3
from datetime import date

class HabitDatabase:
    def __init__(self, db_name="habitpro.db"):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS habits 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at DATE)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS habit_logs 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, habit_id INTEGER, completion_date DATE)''')
        self.conn.commit()

    def add_habit(self, name):
        self.cursor.execute("INSERT INTO habits (name, created_at) VALUES (?, ?)", (name, date.today().isoformat()))
        self.conn.commit()

    def get_all_habits(self):
        self.cursor.execute("SELECT * FROM habits")
        return self.cursor.fetchall()

    def mark_complete(self, habit_id):
        today = date.today().isoformat()
        self.cursor.execute("SELECT id FROM habit_logs WHERE habit_id = ? AND completion_date = ?", (habit_id, today))
        if not self.cursor.fetchone():
            self.cursor.execute("INSERT INTO habit_logs (habit_id, completion_date) VALUES (?, ?)", (habit_id, today))
            self.conn.commit()
            
    def get_logs_for_habit(self, habit_id):
        self.cursor.execute("SELECT completion_date FROM habit_logs WHERE habit_id = ? ORDER BY completion_date DESC", (habit_id,))
        return [row[0] for row in self.cursor.fetchall()]
    
    def delete_habit(self, habit_id):
        # Delete logs first because of Foreign Key relationship
        self.cursor.execute("DELETE FROM habit_logs WHERE habit_id = ?", (habit_id,))
        self.cursor.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        self.conn.commit()