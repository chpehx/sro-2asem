
# -*- coding: utf-8 -*-

import os
import csv
import sqlite3
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime, date

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:
    Figure = None
    FigureCanvasTkAgg = None


# =====================================================
# НАСТРОЙКИ
# =====================================================

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "hospital_ru.db")
PHOTOS_DIR = os.path.join(APP_DIR, "photos")
os.makedirs(PHOTOS_DIR, exist_ok=True)

BG = "#f7efe7"
WHITE = "#fffaf5"
NAVY = "#604638"
ACCENT = "#b87550"
TEXT = "#49382f"
PALE = "#ead8c8"
GREEN = "#71866b"

ROLES = ["Администратор", "Регистратор", "Врач", "Директор"]

INITIAL_USERS = [
    ("admin", "Admin2026!", "Администратор"),
    ("registrar", "Reg2026!", "Регистратор"),
    ("doctor", "Doctor2026!", "Врач"),
    ("director", "Director2026!", "Директор")
]

DOCTORS = [
    ("Иванов Алексей Сергеевич", "Терапевт"),
    ("Петрова Мария Викторовна", "Кардиолог"),
    ("Садыков Нурлан Ерланович", "Невролог"),
    ("Ким Анна Олеговна", "Хирург"),
    ("Ахметова Динара Руслановна", "Врач УЗИ"),
    ("Сергеев Павел Андреевич", "Врач функциональной диагностики"),
    ("Омарова Айгуль Маратовна", "Врач лабораторной диагностики")
]

# Отдельная учётная запись для каждого специалиста.
DOCTOR_ACCOUNTS = [
    ("Иванов Алексей Сергеевич", "therapist", "Therapist2026!", "doctor_therapist.jpg"),
    ("Петрова Мария Викторовна", "cardiologist", "Cardio2026!", "doctor_cardiologist.jpg"),
    ("Садыков Нурлан Ерланович", "neurologist", "Neuro2026!", "doctor_neurologist.jpg"),
    ("Ким Анна Олеговна", "surgeon", "Surgeon2026!", "doctor_surgeon.jpg"),
    ("Ахметова Динара Руслановна", "ultrasound", "Ultra2026!", "doctor_ultrasound.jpg"),
    ("Сергеев Павел Андреевич", "diagnostician", "Diagnos2026!", "doctor_diagnostician.jpg"),
    ("Омарова Айгуль Маратовна", "laboratory", "Lab2026!", "doctor_laboratory.jpg")
]

DEFAULT_USER_PROFILES = {
    "admin": ("Администратор системы", "avatar_admin.jpg"),
    "registrar": ("Регистратор ALEM", "avatar_registrar.jpg"),
    "doctor": ("Врач ALEM", "doctor_therapist.jpg"),
    "director": ("Директор больницы", "avatar_director.jpg")
}

INITIAL_CATEGORIES = [
    "Терапия", "Кардиология", "Неврология",
    "Хирургия", "Диагностика", "Анализы",
    "УЗИ", "Функциональная диагностика"
]


def password_hash(password):
    return hashlib.sha256(
        password.encode("utf-8")
    ).hexdigest()


# =====================================================
# БАЗА ДАННЫХ
# =====================================================

class HospitalDatabase:

    def __init__(self):
        self.connection = sqlite3.connect(DB_PATH)
        self.connection.row_factory = sqlite3.Row
        self.create_tables()
        self.add_initial_data()

    def create_tables(self):
        c = self.connection.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT DEFAULT '',
                iin TEXT DEFAULT '',
                gender TEXT DEFAULT '',
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                status TEXT DEFAULT 'Активен',
                avatar TEXT DEFAULT ''
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                birth_date TEXT,
                phone TEXT,
                notes TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_name TEXT NOT NULL,
                doctor_name TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                appointment_time TEXT NOT NULL,
                reason TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                item_type TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL,
                quantity INTEGER DEFAULT 0,
                image TEXT DEFAULT ''
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_date TEXT NOT NULL,
                cashier TEXT NOT NULL,
                patient_name TEXT NOT NULL,
                doctor_name TEXT NOT NULL,
                subtotal REAL NOT NULL,
                discount REAL NOT NULL,
                total REAL NOT NULL,
                payment_method TEXT NOT NULL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS sale_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id INTEGER NOT NULL,
                service_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                amount REAL NOT NULL
            )
        """)

        self.connection.commit()

        # Исправление старых чеков, у которых сумма оплаты сохранилась как 0.
        # 1) Чеки со старой перестановкой колонок (discount == subtotal, total == 0)
        c.execute("""
            UPDATE sales
            SET discount = 0, total = subtotal
            WHERE (total IS NULL OR total = 0)
              AND subtotal > 0
              AND discount = subtotal
        """)
        # 2) Обычные чеки с пустым total
        c.execute("""
            UPDATE sales
            SET total = subtotal - discount
            WHERE (total IS NULL OR total = 0)
              AND subtotal > discount
        """)
        self.connection.commit()

        # Обновление структуры старой базы данных
        existing = {
            row["name"] for row in
            c.execute("PRAGMA table_info(users)").fetchall()
        }

        additions = {
            "full_name": "TEXT DEFAULT ''",
            "iin": "TEXT DEFAULT ''",
            "gender": "TEXT DEFAULT ''",
            "status": "TEXT DEFAULT 'Активен'",
            "avatar": "TEXT DEFAULT ''"
        }

        for name, definition in additions.items():
            if name not in existing:
                c.execute(
                    f"ALTER TABLE users ADD COLUMN {name} {definition}"
                )

        self.connection.commit()

    def add_initial_data(self):
        c = self.connection.cursor()

        for username, password, role in INITIAL_USERS:
            c.execute("""
                INSERT OR IGNORE INTO users
                (username, password_hash, role, status)
                VALUES (?, ?, ?, 'Активен')
            """, (
                username, password_hash(password), role
            ))

        for username, profile in DEFAULT_USER_PROFILES.items():
            full_name, avatar_name = profile
            c.execute("""
                UPDATE users
                SET full_name=CASE WHEN full_name='' THEN ? ELSE full_name END,
                    avatar=CASE WHEN avatar='' THEN ? ELSE avatar END
                WHERE username=?
            """, (full_name, os.path.join("photos", avatar_name), username))

        for full_name, username, password, photo in DOCTOR_ACCOUNTS:
            c.execute("""
                INSERT OR IGNORE INTO users
                (full_name, username, password_hash, role, status, avatar)
                VALUES (?, ?, ?, 'Врач', 'Активен', ?)
            """, (
                full_name, username, password_hash(password),
                os.path.join("photos", photo)
            ))

        # Старую общую учётную запись doctor отключаем:
        # теперь каждый специалист входит под собственным логином.
        c.execute(
            "UPDATE users SET status='Заблокирован' WHERE username='doctor'"
        )

        for category in INITIAL_CATEGORIES:
            c.execute("""
                INSERT OR IGNORE INTO categories (name)
                VALUES (?)
            """, (category,))

        # Услуга терапевта — 5000 тенге
        c.execute("""
            INSERT OR IGNORE INTO services
            (id, name, item_type, category, description,
             price, quantity)
            VALUES (
                1, 'Приём врача-терапевта',
                'Медицинская услуга', 'Терапия',
                'Первичный осмотр и консультация терапевта',
                5000, 1000
            )
        """)

        other_services = [
            (
                "Приём кардиолога",
                "Медицинская услуга",
                "Кардиология",
                "Консультация кардиолога",
                7000
            ),
            (
                "Приём невролога",
                "Медицинская услуга",
                "Неврология",
                "Консультация невролога",
                6500
            ),
            (
                "Приём хирурга",
                "Медицинская услуга",
                "Хирургия",
                "Консультация хирурга",
                8000
            ),
            (
                "Общий анализ крови",
                "Медицинская услуга",
                "Анализы",
                "Лабораторное исследование",
                3500
            ),
            (
                "УЗИ органов брюшной полости",
                "Медицинская услуга",
                "Диагностика",
                "Ультразвуковое исследование органов брюшной полости",
                8000
            ),
            (
                "УЗИ щитовидной железы",
                "Медицинская услуга",
                "Диагностика",
                "Ультразвуковое исследование щитовидной железы",
                6500
            ),
            (
                "Электрокардиография (ЭКГ)",
                "Медицинская услуга",
                "Диагностика",
                "Регистрация электрической активности сердца",
                4000
            ),
            (
                "Функциональная диагностика",
                "Медицинская услуга",
                "Диагностика",
                "Комплексное функциональное обследование",
                7000
            ),
            (
                "Общий анализ крови",
                "Медицинская услуга",
                "Анализы",
                "Клинический общий анализ крови",
                3500
            )
        ]

        for item in other_services:
            c.execute("""
                INSERT INTO services
                (name, item_type, category, description, price, quantity)
                SELECT ?, ?, ?, ?, ?, 1000
                WHERE NOT EXISTS (
                    SELECT 1 FROM services WHERE name=?
                )
            """, (*item, item[0]))

        # Для каждой существующей учётной записи назначаем аватар,
        # если пользователь ещё не выбрал собственную фотографию.
        rows = c.execute(
            "SELECT id, username, role, avatar FROM users"
        ).fetchall()
        for row in rows:
            if not row["avatar"]:
                if row["role"] == "Врач":
                    match = next(
                        (item for item in DOCTOR_ACCOUNTS
                         if item[1] == row["username"]), None
                    )
                    avatar_name = match[3] if match else "avatar_doctor.jpg"
                else:
                    avatar_name = {
                        "Администратор": "avatar_admin.jpg",
                        "Директор": "avatar_director.jpg",
                        "Регистратор": "avatar_registrar.jpg"
                    }.get(row["role"], "avatar_default.jpg")
                c.execute(
                    "UPDATE users SET avatar=? WHERE id=?",
                    (os.path.join("photos", avatar_name), row["id"])
                )

        self.connection.commit()

    def authenticate(self, username, password):
        return self.connection.execute("""
            SELECT * FROM users
            WHERE username=? AND password_hash=?
              AND status='Активен'
        """, (
            username.strip(),
            password_hash(password)
        )).fetchone()

    def get_user(self, user_id):
        return self.connection.execute(
            "SELECT * FROM users WHERE id=?", (user_id,)
        ).fetchone()

    def users(self, search=""):
        return self.connection.execute("""
            SELECT * FROM users
            WHERE username LIKE ?
               OR full_name LIKE ?
               OR role LIKE ?
            ORDER BY id
        """, (
            f"%{search}%", f"%{search}%", f"%{search}%"
        )).fetchall()

    def save_user(self, data, user_id=None):
        c = self.connection.cursor()

        if user_id:
            if data.get("password"):
                c.execute("""
                    UPDATE users SET
                    full_name=?, iin=?, gender=?,
                    username=?, password_hash=?,
                    role=?, status=?, avatar=?
                    WHERE id=?
                """, (
                    data["full_name"], data["iin"],
                    data["gender"], data["username"],
                    password_hash(data["password"]),
                    data["role"], data["status"],
                    data["avatar"], user_id
                ))
            else:
                c.execute("""
                    UPDATE users SET
                    full_name=?, iin=?, gender=?,
                    username=?, role=?, status=?, avatar=?
                    WHERE id=?
                """, (
                    data["full_name"], data["iin"],
                    data["gender"], data["username"],
                    data["role"], data["status"],
                    data["avatar"], user_id
                ))
        else:
            c.execute("""
                INSERT INTO users
                (full_name, iin, gender, username,
                 password_hash, role, status, avatar)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data["full_name"], data["iin"],
                data["gender"], data["username"],
                password_hash(data["password"]),
                data["role"], data["status"],
                data["avatar"]
            ))

        self.connection.commit()

    def change_profile(self, user_id, username, password=None, avatar=None):
        if password:
            self.connection.execute("""
                UPDATE users SET username=?, password_hash=?, avatar=?
                WHERE id=?
            """, (username, password_hash(password), avatar, user_id))
        else:
            self.connection.execute("""
                UPDATE users SET username=?, avatar=? WHERE id=?
            """, (username, avatar, user_id))
        self.connection.commit()

    def patients(self, search=""):
        return self.connection.execute("""
            SELECT * FROM patients
            WHERE full_name LIKE ? OR phone LIKE ?
            ORDER BY id
        """, (f"%{search}%", f"%{search}%")).fetchall()

    def add_patient(self, name, birth, phone, notes):
        self.connection.execute("""
            INSERT INTO patients
            (full_name, birth_date, phone, notes)
            VALUES (?, ?, ?, ?)
        """, (name, birth, phone, notes))
        self.connection.commit()

    def appointments(self):
        return self.connection.execute("""
            SELECT * FROM appointments
            ORDER BY appointment_date, appointment_time
        """).fetchall()

    def add_appointment(self, patient, doctor, ap_date, ap_time, reason):
        self.connection.execute("""
            INSERT INTO appointments
            (patient_name, doctor_name, appointment_date,
             appointment_time, reason)
            VALUES (?, ?, ?, ?, ?)
        """, (patient, doctor, ap_date, ap_time, reason))
        self.connection.commit()

    def categories(self):
        return self.connection.execute(
            "SELECT * FROM categories ORDER BY id"
        ).fetchall()

    def save_category(self, name, category_id=None):
        if category_id:
            old = self.connection.execute(
                "SELECT name FROM categories WHERE id=?",
                (category_id,)
            ).fetchone()

            self.connection.execute(
                "UPDATE categories SET name=? WHERE id=?",
                (name, category_id)
            )

            if old:
                self.connection.execute(
                    "UPDATE services SET category=? WHERE category=?",
                    (name, old["name"])
                )
        else:
            self.connection.execute(
                "INSERT INTO categories (name) VALUES (?)",
                (name,)
            )

        self.connection.commit()

    def delete_category(self, category_id):
        row = self.connection.execute(
            "SELECT name FROM categories WHERE id=?",
            (category_id,)
        ).fetchone()

        if row:
            used = self.connection.execute(
                "SELECT COUNT(*) FROM services WHERE category=?",
                (row["name"],)
            ).fetchone()[0]

            if used:
                raise ValueError(
                    "Сначала измените категорию у медицинских услуг."
                )

            self.connection.execute(
                "DELETE FROM categories WHERE id=?",
                (category_id,)
            )
            self.connection.commit()

    def services(self, search="", category="Все"):
        sql = """
            SELECT * FROM services
            WHERE name LIKE ?
        """
        params = [f"%{search}%"]

        if category and category != "Все":
            sql += " AND category=?"
            params.append(category)

        sql += " ORDER BY id"

        return self.connection.execute(sql, params).fetchall()

    def save_service(self, data, service_id=None):
        if service_id:
            self.connection.execute("""
                UPDATE services SET
                name=?, item_type=?, category=?,
                description=?, price=?, quantity=?, image=?
                WHERE id=?
            """, (
                data["name"], data["item_type"],
                data["category"], data["description"],
                data["price"], data["quantity"],
                data["image"], service_id
            ))
        else:
            self.connection.execute("""
                INSERT INTO services
                (name, item_type, category, description,
                 price, quantity, image)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data["name"], data["item_type"],
                data["category"], data["description"],
                data["price"], data["quantity"],
                data["image"]
            ))

        self.connection.commit()

    def delete_service(self, service_id):
        self.connection.execute(
            "DELETE FROM services WHERE id=?", (service_id,)
        )
        self.connection.commit()

    def create_sale(self, cashier, patient, doctor, cart,
                    discount, payment_method):
        subtotal = sum(
            item["price"] * item["quantity"] for item in cart
        )
        total = subtotal - discount

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        c = self.connection.cursor()

        c.execute("""
            INSERT INTO sales
            (sale_date, cashier, patient_name, doctor_name,
             subtotal, discount, total, payment_method)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            now, cashier, patient, doctor,
            subtotal, discount, total, payment_method
        ))

        sale_id = c.lastrowid

        for item in cart:
            amount = item["price"] * item["quantity"]

            c.execute("""
                INSERT INTO sale_items
                (sale_id, service_name, quantity, price, amount)
                VALUES (?, ?, ?, ?, ?)
            """, (
                sale_id, item["name"],
                item["quantity"], item["price"], amount
            ))

        self.connection.commit()
        return sale_id, subtotal, total

    def sales(self, search=""):
        return self.connection.execute("""
            SELECT id, sale_date, cashier, patient_name, doctor_name,
                   subtotal, discount,
                   CASE
                       WHEN (total IS NULL OR total = 0)
                            AND subtotal > discount
                       THEN subtotal - discount
                       ELSE total
                   END AS total,
                   payment_method
            FROM sales
            WHERE patient_name LIKE ?
               OR cashier LIKE ?
               OR doctor_name LIKE ?
            ORDER BY id
        """, (
            f"%{search}%", f"%{search}%", f"%{search}%"
        )).fetchall()

    def sale_items(self, sale_id):
        return self.connection.execute("""
            SELECT * FROM sale_items WHERE sale_id=?
        """, (sale_id,)).fetchall()

    def analytics(self, start, end):
        rows = self.connection.execute("""
            SELECT * FROM sales
            WHERE date(sale_date) BETWEEN ? AND ?
            ORDER BY sale_date
        """, (start, end)).fetchall()

        revenue = sum(row["total"] for row in rows)
        return rows, revenue

    def close(self):
        self.connection.close()


# =====================================================
# ГЛАВНОЕ ПРИЛОЖЕНИЕ
# =====================================================

class HospitalApp:

    def __init__(self, root):
        self.root = root
        self.root.title("ALEM — Информационная система больницы")
        self.root.geometry("1200x780")
        self.root.minsize(1000, 650)
        self.root.configure(bg=BG)

        self.db = HospitalDatabase()
        self.current_user = None
        self.cart = []

        self.setup_style()
        self.show_welcome()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            rowheight=30,
            font=("Arial", 9),
            background=WHITE,
            fieldbackground=WHITE,
            foreground=TEXT
        )

        style.configure(
            "Treeview.Heading",
            background=PALE,
            foreground=NAVY,
            font=("Arial", 9, "bold"),
            padding=7
        )

        style.map(
            "Treeview",
            background=[("selected", "#e8c6ad")]
        )

        style.configure(
            "TNotebook.Tab",
            padding=(12, 9),
            font=("Arial", 9, "bold"),
            background=PALE,
            foreground=NAVY
        )

        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=6)

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def button(self, parent, text, command, width=150):
        return tk.Button(
            parent,
            text=text,
            command=command,
            width=max(1, width // 9),
            bg=ACCENT,
            fg=WHITE,
            activebackground=NAVY,
            activeforeground=WHITE,
            relief="flat",
            cursor="hand2",
            font=("Arial", 9, "bold"),
            padx=8,
            pady=7
        )

    def heading(self, parent, text):
        tk.Label(
            parent,
            text=text,
            bg=BG,
            fg=NAVY,
            font=("Arial", 19, "bold")
        ).pack(anchor="w", padx=20, pady=15)

    def add_tab(self, text):
        tab = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(tab, text=text)
        return tab

    def make_tree(self, parent, columns, headings):
        frame = tk.Frame(parent, bg=WHITE)
        frame.pack(fill="both", expand=True, padx=18, pady=12)

        tree = ttk.Treeview(
            frame, columns=columns, show="headings"
        )

        for col, heading in zip(columns, headings):
            tree.heading(col, text=heading)
            tree.column(col, width=125, anchor="center")

        scroll_y = ttk.Scrollbar(
            frame, orient="vertical", command=tree.yview
        )
        scroll_x = ttk.Scrollbar(
            frame, orient="horizontal", command=tree.xview
        )

        tree.configure(
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )

        tree.pack(side="top", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        return tree

    def entry_field(self, parent, label, width=28, default=""):
        frame = tk.Frame(parent, bg=parent.cget("bg"))

        tk.Label(
            frame, text=label,
            bg=parent.cget("bg"), fg=TEXT
        ).pack(anchor="w")

        entry = ttk.Entry(frame, width=width)
        entry.pack(anchor="w", pady=3)

        if default:
            entry.insert(0, default)

        return frame, entry

    def display_avatar(self, parent, path, size=(110, 110)):
        """Показывает фотографию JPG/PNG/GIF или аккуратную заглушку."""
        full_path = path
        if path and not os.path.isabs(path):
            full_path = os.path.join(APP_DIR, path)

        if full_path and os.path.isfile(full_path):
            try:
                if Image is not None:
                    image = Image.open(full_path).convert("RGB")
                    image.thumbnail(size)
                    photo = ImageTk.PhotoImage(image)
                else:
                    photo = tk.PhotoImage(file=full_path)
                label = tk.Label(parent, image=photo, bg=parent.cget("bg"))
                label.image = photo
                label.pack(pady=5)
                return label
            except Exception:
                pass

        placeholder = tk.Label(
            parent, text="👤",
            bg=PALE, fg=NAVY,
            width=8, height=4,
            font=("Arial", 28, "bold")
        )
        placeholder.pack(pady=5)
        return placeholder

    def choose_image_for_entry(self, entry):
        path = filedialog.askopenfilename(
            title="Выберите изображение",
            initialdir=PHOTOS_DIR,
            filetypes=[
                ("Изображения", "*.jpg *.jpeg *.png *.gif *.bmp"),
                ("Все файлы", "*.*")
            ]
        )
        if path:
            entry.delete(0, "end")
            entry.insert(0, os.path.relpath(path, APP_DIR))

    # =================================================
    # 1. ПРИВЕТСТВИЕ
    # =================================================

    def show_welcome(self):
        self.clear()

        panel = tk.Frame(
            self.root, bg=WHITE,
            padx=65, pady=55
        )
        panel.place(relx=.5, rely=.5, anchor="center")

        tk.Label(
            panel, text="✚",
            bg=WHITE, fg=ACCENT,
            font=("Arial", 55, "bold")
        ).pack()

        tk.Label(
            panel, text="ALEM",
            bg=WHITE, fg=NAVY,
            font=("Arial", 38, "bold")
        ).pack()

        tk.Label(
            panel,
            text="БОЛЬНИЦА",
            bg=WHITE, fg=ACCENT,
            font=("Arial", 14, "bold")
        ).pack(pady=5)

        tk.Label(
            panel,
            text="Информационная система управления больницей",
            bg=WHITE, fg=TEXT,
            font=("Arial", 12)
        ).pack(pady=12)

        tk.Label(
            panel,
            text="Регистрация пациентов • Запись к врачу\n"
                 "Медицинские услуги • Касса • Аналитика",
            bg=WHITE, fg="#8b7465",
            font=("Arial", 10),
            justify="center"
        ).pack(pady=15)

        self.button(
            panel, "Перейти к авторизации",
            self.show_login, 240
        ).pack(pady=12)

    # =================================================
    # 2. АВТОРИЗАЦИЯ
    # =================================================

    def show_login(self):
        self.clear()

        panel = tk.Frame(
            self.root, bg=WHITE,
            padx=45, pady=35
        )
        panel.place(relx=.5, rely=.5, anchor="center")

        tk.Label(
            panel, text="✚ ALEM",
            bg=WHITE, fg=NAVY,
            font=("Arial", 26, "bold")
        ).pack(pady=8)

        tk.Label(
            panel, text="Авторизация пользователя",
            bg=WHITE, fg=TEXT,
            font=("Arial", 12)
        ).pack(pady=(0, 20))

        tk.Label(
            panel, text="Логин",
            bg=WHITE, fg=TEXT
        ).pack(anchor="w")

        self.login_entry = ttk.Entry(
            panel, width=35, font=("Arial", 11)
        )
        self.login_entry.pack(pady=(4, 12), ipady=4)

        tk.Label(
            panel, text="Пароль",
            bg=WHITE, fg=TEXT
        ).pack(anchor="w")

        self.password_entry = ttk.Entry(
            panel, width=35, show="●",
            font=("Arial", 11)
        )
        self.password_entry.pack(pady=(4, 18), ipady=4)

        self.password_entry.bind(
            "<Return>", lambda event: self.login()
        )

        self.button(
            panel, "Войти в систему",
            self.login, 250
        ).pack(fill="x")

        self.button(
            panel, "Назад",
            self.show_welcome, 250
        ).pack(fill="x", pady=7)

        tk.Label(
            panel,
            text="ALEM • Медицинская информационная система",
            bg=WHITE, fg="#8b7465",
            font=("Arial", 8)
        ).pack(pady=12)

        self.login_entry.focus_set()

    def login(self):
        user = self.db.authenticate(
            self.login_entry.get(),
            self.password_entry.get()
        )

        if not user:
            messagebox.showerror(
                "Ошибка авторизации",
                "Неверный логин или пароль либо учётная запись заблокирована."
            )
            self.password_entry.delete(0, "end")
            return

        self.current_user = dict(user)
        self.show_main()

    # =================================================
    # 3. ГЛАВНОЕ ОКНО И РОЛИ
    # =================================================

    def show_main(self):
        self.clear()

        header = tk.Frame(
            self.root, bg=NAVY, height=75
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="✚ ALEM",
            bg=NAVY, fg=WHITE,
            font=("Arial", 22, "bold")
        ).pack(side="left", padx=22)

        tk.Label(
            header,
            text=(
                self.current_user["username"]
                + "  |  "
                + self.current_user["role"]
            ),
            bg=NAVY, fg=WHITE,
            font=("Arial", 10)
        ).pack(side="right", padx=15)

        self.button(
            header, "Выйти",
            self.logout, 85
        ).pack(side="right", padx=10, pady=15)

        self.button(
            header, "📊 Аналитика",
            self.open_analytics_window, 150
        ).pack(side="right", padx=6, pady=15)

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(
            fill="both", expand=True,
            padx=15, pady=15
        )

        role = self.current_user["role"]

        self.build_doctors_tab()
        self.build_patients_tab()
        self.build_appointments_tab()
        self.build_services_tab()

        if role in ("Администратор", "Директор"):
            self.build_categories_tab()
            self.build_users_tab()

        if role in (
            "Администратор", "Регистратор", "Директор"
        ):
            self.build_cash_tab()
            self.build_sales_tab()

        if role in ("Администратор", "Директор"):
            self.build_analytics_tab()

        self.build_profile_tab()
        self.build_about_tab()

    # =================================================
    # 4. ЛИЧНЫЙ КАБИНЕТ
    # =================================================

    def build_profile_tab(self):
        tab = self.add_tab("Личный кабинет")
        self.heading(tab, "Личный кабинет пользователя")

        user = self.db.get_user(self.current_user["id"])

        panel = tk.Frame(
            tab, bg=WHITE, padx=25, pady=20
        )
        panel.pack(anchor="nw", padx=25, pady=10)

        self.profile_avatar_path = tk.StringVar(
            value=user["avatar"] or os.path.join("photos", "avatar_default.jpg")
        )
        self.profile_avatar_container = tk.Frame(panel, bg=WHITE)
        self.profile_avatar_container.pack()
        self.display_avatar(
            self.profile_avatar_container,
            self.profile_avatar_path.get(), size=(150, 150)
        )
        avatar_row = tk.Frame(panel, bg=WHITE)
        avatar_row.pack(anchor="w", pady=6)
        tk.Label(
            avatar_row, text="Фотография профиля:",
            bg=WHITE, fg=TEXT
        ).pack(side="left")
        self.button(
            avatar_row, "Выбрать фото",
            self.choose_profile_avatar, 120
        ).pack(side="left", padx=8)

        tk.Label(
            panel,
            text=user["full_name"] or user["username"],
            bg=WHITE, fg=NAVY,
            font=("Arial", 17, "bold")
        ).pack(pady=5)

        tk.Label(
            panel,
            text="Роль: " + user["role"],
            bg=WHITE, fg=TEXT
        ).pack()

        tk.Label(
            panel,
            text="Статус: " + user["status"],
            bg=WHITE, fg=GREEN
        ).pack(pady=5)

        _, self.profile_login = self.entry_field(
            panel, "Новый логин",
            35, user["username"]
        )
        self.profile_login.pack(anchor="w", pady=8)

        _, self.profile_password = self.entry_field(
            panel, "Новый пароль (оставьте пустым, если не меняете)",
            35
        )
        self.profile_password.pack(anchor="w", pady=8)

        self.button(
            panel, "Сохранить изменения",
            self.save_profile, 210
        ).pack(pady=12)

    def choose_profile_avatar(self):
        path = filedialog.askopenfilename(
            title="Выберите фотографию профиля",
            initialdir=PHOTOS_DIR,
            filetypes=[
                ("Изображения", "*.jpg *.jpeg *.png *.gif *.bmp"),
                ("Все файлы", "*.*")
            ]
        )
        if path:
            self.profile_avatar_path.set(os.path.relpath(path, APP_DIR))
            for widget in self.profile_avatar_container.winfo_children():
                widget.destroy()
            self.display_avatar(
                self.profile_avatar_container,
                self.profile_avatar_path.get(), size=(150, 150)
            )

    def save_profile(self):
        username = self.profile_login.get().strip()
        password = self.profile_password.get()

        if not username:
            messagebox.showwarning(
                "Проверка", "Введите логин."
            )
            return

        if password and len(password) < 6:
            messagebox.showwarning(
                "Пароль", "Пароль должен содержать минимум 6 символов."
            )
            return

        try:
            self.db.change_profile(
                self.current_user["id"],
                username, password or None,
                self.profile_avatar_path.get()
            )
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Ошибка", "Этот логин уже занят."
            )
            return

        self.current_user = dict(
            self.db.get_user(self.current_user["id"])
        )

        messagebox.showinfo(
            "Готово", "Данные личного кабинета изменены."
        )
        self.show_main()

    # =================================================
    # 5–6. УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ
    # =================================================

    def build_users_tab(self):
        tab = self.add_tab("Пользователи")
        self.heading(tab, "Управление пользователями")

        bar = tk.Frame(tab, bg=BG)
        bar.pack(fill="x", padx=20)

        tk.Label(
            bar, text="Поиск:",
            bg=BG
        ).pack(side="left")

        self.user_search = ttk.Entry(bar, width=28)
        self.user_search.pack(side="left", padx=5)
        self.user_search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_users()
        )

        self.button(
            bar, "Добавить",
            self.user_form, 105
        ).pack(side="left", padx=4)

        self.button(
            bar, "Редактировать",
            self.edit_user, 125
        ).pack(side="left", padx=4)

        self.button(
            bar, "Блокировать / разблокировать",
            self.toggle_user, 225
        ).pack(side="left", padx=4)

        self.users_tree = self.make_tree(
            tab,
            ("id", "name", "iin", "gender",
             "username", "role", "status"),
            ("ID", "ФИО", "ИИН", "Пол",
             "Логин", "Роль", "Статус")
        )

        self.refresh_users()

    def refresh_users(self):
        if not hasattr(self, "users_tree"):
            return

        for item in self.users_tree.get_children():
            self.users_tree.delete(item)

        for number, row in enumerate(self.db.users(self.user_search.get()), 1):
            self.users_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    number, row["full_name"],
                    row["iin"], row["gender"],
                    row["username"], row["role"],
                    row["status"]
                )
            )

    def user_form(self, user=None):
        win = tk.Toplevel(self.root)
        win.title("Форма пользователя")
        win.geometry("440x610")
        win.configure(bg=BG)
        win.grab_set()

        fields = {}

        for label, key, width in [
            ("ФИО", "full_name", 35),
            ("ИИН", "iin", 35),
            ("Логин", "username", 35),
            ("Пароль", "password", 35),
            ("Аватар (путь к изображению)", "avatar", 35)
        ]:
            frame, entry = self.entry_field(
                win, label, width,
                user[key] if user and key != "password"
                else ""
            )
            frame.pack(anchor="w", padx=25, pady=5)
            fields[key] = entry

            if key == "password":
                entry.configure(show="●")
            if key == "avatar":
                self.button(
                    frame, "Обзор",
                    lambda e=entry: self.choose_image_for_entry(e), 75
                ).pack(side="left", padx=5)

        tk.Label(
            win, text="Пол", bg=BG
        ).pack(anchor="w", padx=25)

        gender = ttk.Combobox(
            win,
            values=["Мужской", "Женский"],
            state="readonly", width=32
        )
        gender.pack(anchor="w", padx=25, pady=5)

        if user:
            gender.set(user["gender"])

        tk.Label(
            win, text="Роль", bg=BG
        ).pack(anchor="w", padx=25)

        role = ttk.Combobox(
            win, values=ROLES,
            state="readonly", width=32
        )
        role.pack(anchor="w", padx=25, pady=5)
        role.set(user["role"] if user else "Врач")

        tk.Label(
            win, text="Статус", bg=BG
        ).pack(anchor="w", padx=25)

        status = ttk.Combobox(
            win,
            values=["Активен", "Заблокирован"],
            state="readonly", width=32
        )
        status.pack(anchor="w", padx=25, pady=5)
        status.set(user["status"] if user else "Активен")

        def save():
            username = fields["username"].get().strip()
            password = fields["password"].get()

            if not username or not role.get():
                messagebox.showwarning(
                    "Проверка",
                    "Логин и роль обязательны."
                )
                return

            if not user and len(password) < 6:
                messagebox.showwarning(
                    "Пароль",
                    "Пароль должен содержать минимум 6 символов."
                )
                return

            if user and user["id"] == self.current_user["id"]:
                if status.get() != "Активен":
                    messagebox.showwarning(
                        "Ограничение",
                        "Нельзя заблокировать собственную учётную запись."
                    )
                    return

            data = {
                key: entry.get().strip()
                for key, entry in fields.items()
            }
            if not data["avatar"]:
                data["avatar"] = os.path.join("photos", "avatar_default.jpg")

            data.update({
                "gender": gender.get(),
                "role": role.get(),
                "status": status.get()
            })

            try:
                self.db.save_user(
                    data, user["id"] if user else None
                )
            except sqlite3.IntegrityError:
                messagebox.showerror(
                    "Ошибка", "Такой логин уже существует."
                )
                return

            win.destroy()
            self.refresh_users()
            messagebox.showinfo(
                "Готово", "Данные пользователя сохранены."
            )

        self.button(
            win, "Сохранить пользователя",
            save, 220
        ).pack(pady=15)

    def selected_user(self):
        selected = self.users_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите пользователя."
            )
            return None

        user_id = int(selected[0])
        return self.db.get_user(user_id)

    def edit_user(self):
        user = self.selected_user()
        if user:
            self.user_form(user)

    def toggle_user(self):
        user = self.selected_user()

        if not user:
            return

        if user["id"] == self.current_user["id"]:
            messagebox.showwarning(
                "Ограничение",
                "Нельзя заблокировать собственную учётную запись."
            )
            return

        new_status = (
            "Заблокирован"
            if user["status"] == "Активен"
            else "Активен"
        )

        self.db.connection.execute(
            "UPDATE users SET status=? WHERE id=?",
            (new_status, user["id"])
        )
        self.db.connection.commit()

        self.refresh_users()

    # =================================================
    # ВРАЧИ
    # =================================================

    def build_doctors_tab(self):
        tab = self.add_tab("Врачи")
        self.heading(tab, "Наши специалисты")

        # Прокручиваемый список: все семь специалистов видны даже
        # в небольшом окне и при низком разрешении экрана.
        outer = tk.Frame(tab, bg=BG)
        outer.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        cards_frame = tk.Frame(canvas, bg=BG)
        window_id = canvas.create_window((0, 0), window=cards_frame, anchor="nw")
        cards_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for number, (name, specialty) in enumerate(DOCTORS, 1):
            card = tk.Frame(cards_frame, bg=WHITE, padx=18, pady=10,
                            highlightbackground=PALE, highlightthickness=1)
            card.pack(fill="x", padx=12, pady=5)
            account = next((item for item in DOCTOR_ACCOUNTS if item[0] == name), None)
            photo_path = os.path.join(PHOTOS_DIR, account[3]) if account else os.path.join(PHOTOS_DIR, "avatar_doctor.jpg")
            image_holder = tk.Frame(card, bg=WHITE)
            image_holder.pack(side="left", padx=12)
            self.display_avatar(image_holder, photo_path, size=(76, 76))
            tk.Label(card, text=f"{number}. {name}\n{specialty}", bg=WHITE,
                     fg=NAVY, font=("Arial", 12, "bold"), justify="left").pack(side="left")

    # =================================================
    # ПАЦИЕНТЫ
    # =================================================

    def build_patients_tab(self):
        tab = self.add_tab("Пациенты")
        self.heading(tab, "Регистрация пациентов")

        form = tk.Frame(
            tab, bg=WHITE, padx=12, pady=12
        )
        form.pack(fill="x", padx=18)

        self.patient_name = ttk.Entry(form, width=28)
        self.patient_birth = ttk.Entry(form, width=18)
        self.patient_phone = ttk.Entry(form, width=20)
        self.patient_notes = ttk.Entry(form, width=30)

        for col, label, entry in [
            (0, "ФИО пациента", self.patient_name),
            (1, "Дата рождения", self.patient_birth),
            (2, "Телефон", self.patient_phone),
            (3, "Примечание", self.patient_notes)
        ]:
            tk.Label(
                form, text=label, bg=WHITE
            ).grid(row=0, column=col, padx=5, sticky="w")
            entry.grid(row=1, column=col, padx=5, pady=5)

        self.button(
            form, "Добавить пациента",
            self.add_patient, 160
        ).grid(row=1, column=4, padx=6)

        search = tk.Frame(tab, bg=BG)
        search.pack(fill="x", padx=20, pady=8)

        tk.Label(
            search, text="Поиск пациента:",
            bg=BG
        ).pack(side="left")

        self.patient_search = ttk.Entry(
            search, width=28
        )
        self.patient_search.pack(side="left", padx=6)
        self.patient_search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_patients()
        )

        self.patient_tree = self.make_tree(
            tab,
            ("id", "name", "birth", "phone", "notes"),
            ("№", "ФИО", "Дата рождения",
             "Телефон", "Примечание")
        )

        self.refresh_patients()

    def add_patient(self):
        name = self.patient_name.get().strip()

        if not name:
            messagebox.showwarning(
                "Проверка", "Введите ФИО пациента."
            )
            return

        self.db.add_patient(
            name,
            self.patient_birth.get().strip(),
            self.patient_phone.get().strip(),
            self.patient_notes.get().strip()
        )

        for entry in (
            self.patient_name, self.patient_birth,
            self.patient_phone, self.patient_notes
        ):
            entry.delete(0, "end")

        self.refresh_patients()

        messagebox.showinfo(
            "Готово", "Пациент добавлен."
        )

    def refresh_patients(self):
        if not hasattr(self, "patient_tree"):
            return

        for item in self.patient_tree.get_children():
            self.patient_tree.delete(item)

        for number, row in enumerate(
            self.db.patients(self.patient_search.get()), 1
        ):
            self.patient_tree.insert(
                "", "end",
                values=(
                    number, row["full_name"],
                    row["birth_date"], row["phone"],
                    row["notes"]
                )
            )

    # =================================================
    # ЗАПИСЬ НА ПРИЁМ
    # =================================================

    def build_appointments_tab(self):
        tab = self.add_tab("Запись на приём")
        self.heading(tab, "Запись пациентов к врачу")

        form = tk.Frame(
            tab, bg=WHITE, padx=15, pady=15
        )
        form.pack(fill="x", padx=18)

        self.ap_patient = ttk.Entry(form, width=30)
        self.ap_date = ttk.Entry(form, width=20)
        self.ap_time = ttk.Entry(form, width=20)
        self.ap_reason = ttk.Entry(form, width=35)

        tk.Label(
            form, text="Пациент", bg=WHITE
        ).grid(row=0, column=0, sticky="w")

        self.ap_patient.grid(row=1, column=0, padx=5)

        tk.Label(
            form, text="Дата ДД.ММ.ГГГГ", bg=WHITE
        ).grid(row=0, column=1, sticky="w")

        self.ap_date.grid(row=1, column=1, padx=5)

        tk.Label(
            form, text="Время ЧЧ:ММ", bg=WHITE
        ).grid(row=0, column=2, sticky="w")

        self.ap_time.grid(row=1, column=2, padx=5)

        tk.Label(
            form, text="Врач", bg=WHITE
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))

        self.ap_doctor = ttk.Combobox(
            form, state="readonly", width=28,
            values=[
                name + " — " + specialty
                for name, specialty in DOCTORS
            ]
        )
        self.ap_doctor.grid(
            row=3, column=0, padx=5, pady=5
        )

        tk.Label(
            form, text="Причина обращения", bg=WHITE
        ).grid(row=2, column=1, sticky="w", pady=(8, 0))

        self.ap_reason.grid(
            row=3, column=1, columnspan=2,
            padx=5, pady=5, sticky="w"
        )

        self.button(
            form, "Создать запись",
            self.add_appointment, 150
        ).grid(row=3, column=3, padx=8)

        self.appointment_tree = self.make_tree(
            tab,
            ("id", "patient", "doctor", "date", "time", "reason"),
            ("№", "Пациент", "Врач", "Дата",
             "Время", "Причина")
        )

        self.refresh_appointments()

    def add_appointment(self):
        patient = self.ap_patient.get().strip()
        doctor = self.ap_doctor.get().strip()
        ap_date = self.ap_date.get().strip()
        ap_time = self.ap_time.get().strip()

        if not all((patient, doctor, ap_date, ap_time)):
            messagebox.showwarning(
                "Проверка", "Заполните пациента, врача, дату и время."
            )
            return

        try:
            datetime.strptime(ap_date, "%d.%m.%Y")
            datetime.strptime(ap_time, "%H:%M")
        except ValueError:
            messagebox.showerror(
                "Формат",
                "Дата: ДД.ММ.ГГГГ. Время: ЧЧ:ММ."
            )
            return

        self.db.add_appointment(
            patient, doctor, ap_date,
            ap_time, self.ap_reason.get().strip()
        )

        self.refresh_appointments()

        for entry in (
            self.ap_patient, self.ap_date,
            self.ap_time, self.ap_reason
        ):
            entry.delete(0, "end")

        self.ap_doctor.set("")

        messagebox.showinfo(
            "Готово", "Запись на приём создана."
        )

    def refresh_appointments(self):
        if not hasattr(self, "appointment_tree"):
            return

        for item in self.appointment_tree.get_children():
            self.appointment_tree.delete(item)

        for number, row in enumerate(
            self.db.appointments(), 1
        ):
            self.appointment_tree.insert(
                "", "end",
                values=(
                    number, row["patient_name"],
                    row["doctor_name"],
                    row["appointment_date"],
                    row["appointment_time"],
                    row["reason"]
                )
            )

    # =================================================
    # 7–8. КАТАЛОГ УСЛУГ И ФОРМА
    # =================================================

    def build_services_tab(self):
        tab = self.add_tab("Медицинские услуги")
        self.heading(tab, "Каталог медицинских услуг")

        bar = tk.Frame(tab, bg=BG)
        bar.pack(fill="x", padx=18)

        tk.Label(bar, text="Поиск:", bg=BG).pack(side="left")

        self.service_search = ttk.Entry(bar, width=22)
        self.service_search.pack(side="left", padx=5)
        self.service_search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_services()
        )

        self.service_filter = ttk.Combobox(
            bar,
            values=["Все"] + [row["name"] for row in self.db.categories()],
            state="readonly", width=18
        )
        self.service_filter.set("Все")
        self.service_filter.pack(side="left", padx=5)
        self.service_filter.bind(
            "<<ComboboxSelected>>",
            lambda event: self.refresh_services()
        )

        if self.current_user["role"] in (
            "Администратор", "Директор"
        ):
            self.button(
                bar, "Добавить",
                self.service_form, 100
            ).pack(side="left", padx=4)

            self.button(
                bar, "Изменить",
                self.edit_service, 95
            ).pack(side="left", padx=4)

            self.button(
                bar, "Удалить",
                self.delete_service, 90
            ).pack(side="left", padx=4)

        self.services_tree = self.make_tree(
            tab,
            ("id", "name", "type", "category",
             "description", "price", "quantity", "image"),
            ("ID", "Название", "Тип", "Категория",
             "Описание", "Цена ₸", "Кол-во", "Изображение")
        )

        self.refresh_services()

    def refresh_services(self):
        if not hasattr(self, "services_tree"):
            return

        for item in self.services_tree.get_children():
            self.services_tree.delete(item)

        for number, row in enumerate(self.db.services(
            self.service_search.get(),
            self.service_filter.get()
        ), 1):
            self.services_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    number, row["name"],
                    row["item_type"], row["category"],
                    row["description"], row["price"],
                    row["quantity"], row["image"]
                )
            )

    def selected_service(self):
        selected = self.services_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите услугу."
            )
            return None

        service_id = int(selected[0])

        return self.db.connection.execute(
            "SELECT * FROM services WHERE id=?",
            (service_id,)
        ).fetchone()

    def service_form(self, service=None):
        win = tk.Toplevel(self.root)
        win.title("Форма медицинской услуги")
        win.geometry("420x550")
        win.configure(bg=BG)
        win.grab_set()

        fields = {}

        for label, key in [
            ("Название", "name"),
            ("Описание", "description"),
            ("Цена, тенге", "price"),
            ("Количество", "quantity"),
            ("Изображение (путь)", "image")
        ]:
            frame, entry = self.entry_field(
                win, label, 36,
                service[key] if service else ""
            )
            frame.pack(anchor="w", padx=25, pady=6)
            fields[key] = entry

        tk.Label(win, text="Тип", bg=BG).pack(anchor="w", padx=25)

        typ = ttk.Combobox(
            win,
            values=["Медицинская услуга", "Товар"],
            state="readonly", width=33
        )
        typ.pack(anchor="w", padx=25)
        typ.set(
            service["item_type"]
            if service else "Медицинская услуга"
        )

        tk.Label(
            win, text="Категория", bg=BG
        ).pack(anchor="w", padx=25, pady=(8, 0))

        cat = ttk.Combobox(
            win,
            values=[
                row["name"] for row in self.db.categories()
            ],
            state="readonly", width=33
        )
        cat.pack(anchor="w", padx=25)
        cat.set(service["category"] if service else "Терапия")

        def save():
            try:
                price = float(
                    fields["price"].get().replace(",", ".")
                )
                quantity = int(fields["quantity"].get() or "0")

                if price < 0 or quantity < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Ошибка", "Проверьте цену и количество."
                )
                return

            data = {
                key: fields[key].get().strip()
                for key in fields
            }

            data.update({
                "price": price,
                "quantity": quantity,
                "item_type": typ.get(),
                "category": cat.get()
            })

            if not data["name"] or not data["category"]:
                messagebox.showwarning(
                    "Проверка", "Введите название и категорию."
                )
                return

            self.db.save_service(
                data, service["id"] if service else None
            )

            win.destroy()
            self.refresh_services()
            self.refresh_cash_services()

        self.button(
            win, "Сохранить",
            save, 180
        ).pack(pady=18)

    def edit_service(self):
        service = self.selected_service()
        if service:
            self.service_form(service)

    def delete_service(self):
        service = self.selected_service()

        if service and messagebox.askyesno(
            "Подтверждение", "Удалить услугу?"
        ):
            self.db.delete_service(service["id"])
            self.refresh_services()
            self.refresh_cash_services()

    # =================================================
    # 9. КАТЕГОРИИ
    # =================================================

    def build_categories_tab(self):
        tab = self.add_tab("Категории")
        self.heading(tab, "Управление категориями")

        form = tk.Frame(
            tab, bg=WHITE, padx=15, pady=12
        )
        form.pack(fill="x", padx=18)

        self.category_entry = ttk.Entry(
            form, width=35
        )
        self.category_entry.pack(side="left", padx=5)

        self.button(
            form, "Добавить",
            self.add_category, 105
        ).pack(side="left", padx=5)

        self.button(
            form, "Изменить",
            self.edit_category, 105
        ).pack(side="left", padx=5)

        self.button(
            form, "Удалить",
            self.delete_category, 100
        ).pack(side="left", padx=5)

        self.category_tree = self.make_tree(
            tab,
            ("id", "name"),
            ("ID", "Название категории")
        )

        self.refresh_categories()

    def refresh_categories(self):
        if not hasattr(self, "category_tree"):
            return

        for item in self.category_tree.get_children():
            self.category_tree.delete(item)

        for number, row in enumerate(self.db.categories(), 1):
            self.category_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(number, row["name"])
            )

    def add_category(self):
        name = self.category_entry.get().strip()

        if not name:
            messagebox.showwarning(
                "Проверка", "Введите название."
            )
            return

        try:
            self.db.save_category(name)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Ошибка", "Такая категория уже существует."
            )
            return

        self.category_entry.delete(0, "end")
        self.refresh_categories()
        self.refresh_services()

    def edit_category(self):
        selected = self.category_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите категорию."
            )
            return

        old_name = self.category_tree.item(
            selected[0], "values"
        )[1]
        cid = selected[0]

        name = simpledialog.askstring(
            "Изменение категории",
            "Новое название:",
            initialvalue=old_name
        )

        if name and name.strip():
            try:
                self.db.save_category(name.strip(), int(cid))
            except sqlite3.IntegrityError:
                messagebox.showerror(
                    "Ошибка", "Такая категория уже существует."
                )
                return

            self.refresh_categories()
            self.refresh_services()

    def delete_category(self):
        selected = self.category_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите категорию."
            )
            return

        name = self.category_tree.item(
            selected[0], "values"
        )[1]
        cid = selected[0]

        if messagebox.askyesno(
            "Удаление", f"Удалить категорию «{name}»?"
        ):
            try:
                self.db.delete_category(int(cid))
            except ValueError as error:
                messagebox.showwarning(
                    "Нельзя удалить", str(error)
                )
                return

            self.refresh_categories()

    # =================================================
    # 10–12. КАССА, КОРЗИНА И ОПЛАТА
    # =================================================

    def build_cash_tab(self):
        tab = self.add_tab("Касса")
        self.heading(tab, "Касса — медицинские услуги")

        top = tk.Frame(
            tab, bg=WHITE, padx=12, pady=12
        )
        top.pack(fill="x", padx=18)

        tk.Label(
            top, text="Пациент:", bg=WHITE
        ).grid(row=0, column=0)

        self.cash_patient = ttk.Entry(top, width=27)
        self.cash_patient.grid(row=0, column=1, padx=5)

        tk.Label(
            top, text="Врач:", bg=WHITE
        ).grid(row=0, column=2, padx=(12, 0))

        self.cash_doctor = ttk.Combobox(
            top, state="readonly", width=37,
            values=[
                name + " — " + specialty
                for name, specialty in DOCTORS
            ]
        )
        self.cash_doctor.grid(row=0, column=3, padx=5)

        middle = tk.Frame(tab, bg=BG)
        middle.pack(
            fill="both", expand=True,
            padx=18, pady=10
        )

        left = tk.Frame(
            middle, bg=WHITE, padx=8, pady=8
        )
        left.pack(
            side="left", fill="both",
            expand=True, padx=(0, 6)
        )

        tk.Label(
            left, text="Каталог услуг",
            bg=WHITE, fg=NAVY,
            font=("Arial", 12, "bold")
        ).pack(anchor="w")

        self.cash_service_tree = ttk.Treeview(
            left,
            columns=("id", "name", "price"),
            show="headings"
        )

        for col, heading, width in [
            ("id", "ID", 40),
            ("name", "Услуга", 230),
            ("price", "Цена ₸", 90)
        ]:
            self.cash_service_tree.heading(
                col, text=heading
            )
            self.cash_service_tree.column(
                col, width=width
            )

        self.cash_service_tree.pack(
            fill="both", expand=True, pady=8
        )

        self.button(
            left, "Добавить в корзину",
            self.add_to_cart, 175
        ).pack(pady=5)

        right = tk.Frame(
            middle, bg=WHITE, padx=8, pady=8
        )
        right.pack(
            side="left", fill="both",
            expand=True, padx=(6, 0)
        )

        tk.Label(
            right, text="Корзина",
            bg=WHITE, fg=NAVY,
            font=("Arial", 12, "bold")
        ).pack(anchor="w")

        self.cart_tree = ttk.Treeview(
            right,
            columns=("name", "qty", "price", "sum"),
            show="headings"
        )

        for col, heading in [
            ("name", "Услуга"),
            ("qty", "Количество"),
            ("price", "Цена"),
            ("sum", "Сумма")
        ]:
            self.cart_tree.heading(col, text=heading)

        self.cart_tree.pack(
            fill="both", expand=True, pady=8
        )

        buttons = tk.Frame(right, bg=WHITE)
        buttons.pack(fill="x")

        self.button(
            buttons, "Удалить",
            self.remove_cart_item, 95
        ).pack(side="left", padx=3)

        self.button(
            buttons, "Очистить",
            self.clear_cart, 95
        ).pack(side="left", padx=3)

        self.cart_total_label = tk.Label(
            tab, text="Итого: 0 ₸",
            bg=BG, fg=NAVY,
            font=("Arial", 17, "bold")
        )
        self.cart_total_label.pack(
            anchor="e", padx=25
        )

        self.button(
            tab, "Перейти к оплате",
            self.checkout, 190
        ).pack(anchor="e", padx=25, pady=12)

        self.refresh_cash_services()
        self.refresh_cart()

    def refresh_cash_services(self):
        if not hasattr(self, "cash_service_tree"):
            return

        for item in self.cash_service_tree.get_children():
            self.cash_service_tree.delete(item)

        for number, row in enumerate(self.db.services(), 1):
            self.cash_service_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    number, row["name"],
                    f'{row["price"]:.0f}'
                )
            )

    def add_to_cart(self):
        selected = self.cash_service_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите услугу."
            )
            return

        values = self.cash_service_tree.item(
            selected[0], "values"
        )
        sid = selected[0]
        name = values[1]
        price = values[2]

        existing = next(
            (item for item in self.cart
             if item["id"] == int(sid)),
            None
        )

        if existing:
            existing["quantity"] += 1
        else:
            self.cart.append({
                "id": int(sid),
                "name": name,
                "price": float(price),
                "quantity": 1
            })

        self.refresh_cart()

    def refresh_cart(self):
        if not hasattr(self, "cart_tree"):
            return

        for item in self.cart_tree.get_children():
            self.cart_tree.delete(item)

        total = 0

        for item in self.cart:
            amount = item["price"] * item["quantity"]
            total += amount

            self.cart_tree.insert(
                "", "end",
                values=(
                    item["name"],
                    item["quantity"],
                    f'{item["price"]:.0f}',
                    f'{amount:.0f}'
                )
            )

        self.cart_total_label.config(
            text=f"Итого: {total:.0f} ₸"
        )

    def remove_cart_item(self):
        selected = self.cart_tree.selection()

        if not selected:
            return

        name = self.cart_tree.item(
            selected[0], "values"
        )[0]

        self.cart = [
            item for item in self.cart
            if item["name"] != name
        ]

        self.refresh_cart()

    def clear_cart(self):
        self.cart = []
        self.refresh_cart()

    def checkout(self):
        if not self.cart:
            messagebox.showwarning(
                "Корзина", "Добавьте услугу в корзину."
            )
            return

        patient = self.cash_patient.get().strip()
        doctor = self.cash_doctor.get().strip()

        if not patient or not doctor:
            messagebox.showwarning(
                "Данные",
                "Укажите пациента и врача."
            )
            return

        subtotal = sum(
            item["price"] * item["quantity"]
            for item in self.cart
        )

        win = tk.Toplevel(self.root)
        win.title("Оформление оплаты")
        win.geometry("390x370")
        win.configure(bg=BG)
        win.grab_set()

        tk.Label(
            win, text=f"Сумма: {subtotal:.0f} ₸",
            bg=BG, fg=NAVY,
            font=("Arial", 17, "bold")
        ).pack(pady=15)

        tk.Label(
            win, text="Скидка, ₸",
            bg=BG
        ).pack()

        discount_entry = ttk.Entry(
            win, width=25
        )
        discount_entry.insert(0, "0")
        discount_entry.pack(pady=6)

        tk.Label(
            win, text="Способ оплаты",
            bg=BG
        ).pack(pady=(10, 0))

        method = ttk.Combobox(
            win,
            values=[
                "Наличные",
                "Банковская карта",
                "Перевод"
            ],
            state="readonly", width=23
        )
        method.set("Банковская карта")
        method.pack(pady=6)

        total_label = tk.Label(
            win, text=f"К оплате: {subtotal:.0f} ₸",
            bg=BG, fg=GREEN,
            font=("Arial", 13, "bold")
        )
        total_label.pack(pady=10)

        def update_total(*args):
            try:
                discount = float(
                    discount_entry.get().replace(",", ".")
                )
                if 0 <= discount <= subtotal:
                    total_label.config(
                        text=f"К оплате: {subtotal-discount:.0f} ₸"
                    )
            except ValueError:
                pass

        discount_entry.bind(
            "<KeyRelease>", update_total
        )

        def confirm():
            try:
                discount = float(
                    discount_entry.get().replace(",", ".")
                )

                if discount < 0 or discount > subtotal:
                    raise ValueError

            except ValueError:
                messagebox.showerror(
                    "Ошибка",
                    "Скидка должна быть от 0 до суммы заказа."
                )
                return

            if not method.get():
                messagebox.showwarning(
                    "Оплата", "Выберите способ оплаты."
                )
                return

            sale_id, sub, total = self.db.create_sale(
                self.current_user["username"],
                patient, doctor,
                self.cart, discount, method.get()
            )

            win.destroy()
            self.cart = []
            self.refresh_cart()
            self.refresh_sales()
            self.refresh_analytics()

            messagebox.showinfo(
                "Оплата успешна",
                f"Чек №{sale_id}\n"
                f"Пациент: {patient}\n"
                f"Врач: {doctor}\n"
                f"Сумма: {sub:.0f} ₸\n"
                f"Скидка: {discount:.0f} ₸\n"
                f"ИТОГО: {total:.0f} ₸"
            )

        self.button(
            win, "Подтвердить оплату",
            confirm, 220
        ).pack(pady=10)

    # =================================================
    # 13–14. ИСТОРИЯ ПРОДАЖ И ЧЕК
    # =================================================

    def build_sales_tab(self):
        tab = self.add_tab("История продаж")
        self.heading(tab, "История оплаченных услуг")

        bar = tk.Frame(tab, bg=BG)
        bar.pack(fill="x", padx=18)

        tk.Label(
            bar, text="Поиск:",
            bg=BG
        ).pack(side="left")

        self.sales_search = ttk.Entry(
            bar, width=28
        )
        self.sales_search.pack(side="left", padx=6)
        self.sales_search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_sales()
        )

        self.button(
            bar, "Карточка операции",
            self.open_sale, 175
        ).pack(side="left", padx=8)

        self.sales_tree = self.make_tree(
            tab,
            ("id", "date", "patient", "doctor",
             "cashier", "total", "payment"),
            ("№", "Дата", "Пациент", "Врач",
             "Кассир", "Сумма ₸", "Оплата")
        )

        self.refresh_sales()

    def refresh_sales(self):
        if not hasattr(self, "sales_tree"):
            return

        for item in self.sales_tree.get_children():
            self.sales_tree.delete(item)

        for number, row in enumerate(self.db.sales(self.sales_search.get()), 1):
            self.sales_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    number, row["sale_date"],
                    row["patient_name"], row["doctor_name"],
                    row["cashier"], f'{row["total"]:.0f}',
                    row["payment_method"]
                )
            )

    def open_sale(self):
        selected = self.sales_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор", "Выберите операцию."
            )
            return

        sale_id = int(selected[0])

        sale = self.db.connection.execute(
            """
            SELECT id, sale_date, cashier, patient_name, doctor_name,
                   subtotal, discount,
                   CASE
                       WHEN (total IS NULL OR total = 0)
                            AND subtotal > discount
                       THEN subtotal - discount
                       ELSE total
                   END AS total,
                   payment_method
            FROM sales WHERE id=?
            """,
            (sale_id,)
        ).fetchone()

        items = self.db.sale_items(sale_id)

        win = tk.Toplevel(self.root)
        win.title(f"Чек №{sale_id}")
        win.geometry("700x480")
        win.configure(bg=BG)

        details = (
            f"ЧЕК № {sale_id}\n"
            f"Дата: {sale['sale_date']}\n"
            f"Пациент: {sale['patient_name']}\n"
            f"Врач: {sale['doctor_name']}\n"
            f"Кассир: {sale['cashier']}\n"
            f"Оплата: {sale['payment_method']}"
        )

        tk.Label(
            win, text=details,
            bg=BG, fg=TEXT,
            justify="left",
            font=("Arial", 10)
        ).pack(anchor="w", padx=20, pady=15)

        tree = self.make_tree(
            win,
            ("name", "qty", "price", "amount"),
            ("Услуга", "Количество", "Цена", "Сумма")
        )

        for item in items:
            tree.insert(
                "", "end",
                values=(
                    item["service_name"],
                    item["quantity"],
                    item["price"],
                    item["amount"]
                )
            )

        tk.Label(
            win,
            text=(
                f"Сумма: {sale['subtotal']:.0f} ₸   "
                f"Скидка: {sale['discount']:.0f} ₸   "
                f"ИТОГО: {sale['total']:.0f} ₸"
            ),
            bg=BG, fg=NAVY,
            font=("Arial", 13, "bold")
        ).pack(pady=10)

    # =================================================
    # 15. АНАЛИТИКА БОЛЬНИЦЫ И ГРАФИКИ MATPLOTLIB
    # =================================================

    def build_analytics_tab(self):
        tab = self.add_tab("📊 Аналитика")
        self._analytics_tab_state = self._init_analytics_panel(tab, is_popup=False)
        self._refresh_analytics_state(self._analytics_tab_state)

    def open_analytics_window(self):
        """Открывает отдельное окно аналитики для любого вошедшего пользователя."""
        if getattr(self, "analytics_window", None) is not None:
            try:
                if self.analytics_window.winfo_exists():
                    self.analytics_window.lift()
                    self.analytics_window.focus_force()
                    self._refresh_analytics_state(getattr(self, "_analytics_win_state", None))
                    return
            except tk.TclError:
                pass

        win = tk.Toplevel(self.root)
        self.analytics_window = win
        win.title("ALEM — Аналитика больницы")
        win.geometry("1180x820")
        win.minsize(960, 680)
        win.configure(bg=BG)

        top = tk.Frame(win, bg=NAVY, padx=18, pady=10)
        top.pack(fill="x")
        tk.Label(
            top, text="📊 АНАЛИТИКА БОЛЬНИЦЫ ALEM",
            bg=NAVY, fg=WHITE, font=("Arial", 16, "bold")
        ).pack(side="left")
        tk.Label(
            top, text="Показатели и графики рассчитываются по фактическим оплатам",
            bg=NAVY, fg=WHITE, font=("Arial", 9)
        ).pack(side="right", padx=8)

        self._analytics_win_state = self._init_analytics_panel(win, is_popup=True, parent_win=win)
        win.protocol("WM_DELETE_WINDOW", win.destroy)
        self._refresh_analytics_state(self._analytics_win_state)

    def _init_analytics_panel(self, container, is_popup=False, parent_win=None):
        state = {
            "container": container,
            "parent_win": parent_win or self.root,
            "is_popup": is_popup,
        }

        filters = tk.Frame(container, bg=WHITE, padx=14, pady=9)
        filters.pack(fill="x", padx=14, pady=(10, 6))
        tk.Label(filters, text="Период с:", bg=WHITE, fg=TEXT, font=("Arial", 9, "bold")).pack(side="left")
        period = self.db.connection.execute(
            "SELECT MIN(date(sale_date)) AS first_day, MAX(date(sale_date)) AS last_day FROM sales"
        ).fetchone()
        first_day = period["first_day"] if period and period["first_day"] else date.today().replace(day=1).strftime("%Y-%m-%d")
        last_day = period["last_day"] if period and period["last_day"] else date.today().strftime("%Y-%m-%d")

        ent_start = ttk.Entry(filters, width=12)
        ent_start.insert(0, datetime.strptime(first_day, "%Y-%m-%d").strftime("%d.%m.%Y"))
        ent_start.pack(side="left", padx=6)

        tk.Label(filters, text="по:", bg=WHITE, fg=TEXT, font=("Arial", 9, "bold")).pack(side="left", padx=(6, 0))
        ent_end = ttk.Entry(filters, width=12)
        ent_end.insert(0, datetime.strptime(last_day, "%Y-%m-%d").strftime("%d.%m.%Y"))
        ent_end.pack(side="left", padx=6)

        state["start"] = ent_start
        state["end"] = ent_end

        self.button(
            filters, "Обновить аналитику",
            lambda s=state: self._refresh_analytics_state(s), 170
        ).pack(side="left", padx=10)
        self.button(
            filters, "Весь период",
            lambda s=state: self._analytics_all_period_state(s), 115
        ).pack(side="left", padx=3)
        self.button(
            filters, "Экспорт CSV",
            lambda s=state: self._export_analytics_csv(s), 120
        ).pack(side="right", padx=3)

        kpi_frame = tk.Frame(container, bg=BG)
        kpi_frame.pack(fill="x", padx=12, pady=4)
        kpis = {}
        kpi_defs = [
            ("revenue", "ОБЩАЯ ВЫРУЧКА"),
            ("count", "ОПЛАЧЕННЫЕ ЧЕКИ"),
            ("average", "СРЕДНИЙ ЧЕК"),
            ("minimum", "МИНИМАЛЬНЫЙ ЧЕК"),
            ("maximum", "МАКСИМАЛЬНЫЙ ЧЕК"),
            ("discount", "СУММА СКИДОК")
        ]
        for column in range(6):
            kpi_frame.grid_columnconfigure(column, weight=1, uniform="kpi")
        for index, (key, caption) in enumerate(kpi_defs):
            card = tk.Frame(kpi_frame, bg=WHITE, padx=8, pady=7,
                            highlightbackground=PALE, highlightthickness=1)
            card.grid(row=0, column=index, sticky="nsew", padx=3, pady=2)
            tk.Label(card, text=caption, bg=WHITE, fg=TEXT, font=("Arial", 8, "bold")).pack()
            value = tk.Label(card, text="0 ₸" if key != "count" else "0", bg=WHITE, fg=NAVY,
                             font=("Arial", 13, "bold"))
            value.pack(pady=(3, 0))
            kpis[key] = value
        state["kpis"] = kpis

        nb = ttk.Notebook(container)
        nb.pack(fill="both", expand=True, padx=14, pady=(4, 10))
        tab_charts = tk.Frame(nb, bg=WHITE)
        tab_tables = tk.Frame(nb, bg=BG)
        nb.add(tab_charts, text="  📈 Графики и диаграммы  ")
        nb.add(tab_tables, text="  📋 Сводные таблицы и рейтинг  ")

        chart_msg = tk.Label(tab_charts, text="", bg=WHITE, fg=TEXT, font=("Arial", 9))
        chart_msg.pack(fill="x", padx=10, pady=(6, 0))
        chart_frame = tk.Frame(tab_charts, bg=WHITE, padx=6, pady=4)
        chart_frame.pack(fill="both", expand=True)
        state["chart_msg"] = chart_msg
        state["chart_frame"] = chart_frame

        tables = tk.Frame(tab_tables, bg=BG)
        tables.pack(fill="both", expand=True, padx=6, pady=6)
        left = tk.Frame(tables, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right = tk.Frame(tables, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(left, text="Выручка и количество приёмов по врачам",
                 bg=BG, fg=NAVY, font=("Arial", 10, "bold")).pack(anchor="w", pady=(3, 4))
        doc_tree = self.make_tree(
            left, ("number", "doctor", "checks", "revenue"),
            ("№", "Врач", "Чеков", "Выручка, ₸")
        )
        for col, w, anc in [("number", 40, "center"), ("doctor", 250, "w"), ("checks", 65, "center"), ("revenue", 110, "center")]:
            doc_tree.column(col, width=w, anchor=anc)

        tk.Label(right, text="Популярность медицинских услуг",
                 bg=BG, fg=NAVY, font=("Arial", 10, "bold")).pack(anchor="w", pady=(3, 4))
        srv_tree = self.make_tree(
            right, ("number", "service", "qty", "revenue"),
            ("№", "Медицинская услуга", "Кол-во", "Выручка, ₸")
        )
        srv_tree.configure(height=6)
        for col, w, anc in [("number", 40, "center"), ("service", 240, "w"), ("qty", 65, "center"), ("revenue", 110, "center")]:
            srv_tree.column(col, width=w, anchor=anc)

        tk.Label(right, text="Выручка по категориям",
                 bg=BG, fg=NAVY, font=("Arial", 10, "bold")).pack(anchor="w", pady=(6, 4))
        cat_tree = self.make_tree(
            right, ("number", "category", "qty", "revenue"),
            ("№", "Категория", "Кол-во", "Выручка, ₸")
        )
        cat_tree.configure(height=5)
        for col, w, anc in [("number", 40, "center"), ("category", 230, "w"), ("qty", 70, "center"), ("revenue", 110, "center")]:
            cat_tree.column(col, width=w, anchor=anc)
        state["doc_tree"] = doc_tree
        state["srv_tree"] = srv_tree
        state["cat_tree"] = cat_tree
        return state

    def _analytics_all_period_state(self, state):
        if not state:
            return
        row = self.db.connection.execute(
            "SELECT MIN(date(sale_date)) AS first_day, MAX(date(sale_date)) AS last_day FROM sales"
        ).fetchone()
        if not row or not row["first_day"]:
            messagebox.showinfo("Аналитика", "Пока нет оплаченных операций.", parent=state["parent_win"])
            return
        state["start"].delete(0, "end")
        state["start"].insert(0, datetime.strptime(row["first_day"], "%Y-%m-%d").strftime("%d.%m.%Y"))
        state["end"].delete(0, "end")
        state["end"].insert(0, datetime.strptime(row["last_day"], "%Y-%m-%d").strftime("%d.%m.%Y"))
        self._refresh_analytics_state(state)

    def _export_analytics_csv(self, state):
        if not state:
            return
        try:
            start = datetime.strptime(state["start"].get().strip(), "%d.%m.%Y").strftime("%Y-%m-%d")
            end = datetime.strptime(state["end"].get().strip(), "%d.%m.%Y").strftime("%Y-%m-%d")
            if start > end:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Неверный период", "Введите даты в формате ДД.ММ.ГГГГ и проверьте их порядок.",
                parent=state["parent_win"]
            )
            return

        path = filedialog.asksaveasfilename(
            parent=state["parent_win"],
            defaultextension=".csv",
            filetypes=[("CSV файлы", "*.csv")],
            initialfile="alem_hospital_analytics.csv"
        )
        if not path:
            return
        rows = self.db.connection.execute("""
            SELECT id, sale_date, cashier, patient_name, doctor_name, subtotal, discount, total, payment_method
            FROM sales WHERE date(sale_date) BETWEEN ? AND ? ORDER BY id
        """, (start, end)).fetchall()
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["ID", "Дата", "Кассир", "Пациент", "Врач", "Подытог", "Скидка", "Итого", "Оплата"])
            for r in rows:
                writer.writerow([r["id"], r["sale_date"], r["cashier"], r["patient_name"],
                                 r["doctor_name"], r["subtotal"], r["discount"], r["total"], r["payment_method"]])
        messagebox.showinfo("Экспорт", f"Отчёт сохранён:\n{path}", parent=state["parent_win"])

    def refresh_analytics(self):
        for attr in ("_analytics_tab_state", "_analytics_win_state"):
            st = getattr(self, attr, None)
            if st:
                try:
                    if st["container"].winfo_exists():
                        self._refresh_analytics_state(st)
                except tk.TclError:
                    pass

    def analytics_all_period(self):
        self._analytics_all_period_state(getattr(self, "_analytics_win_state", None))

    def refresh_analytics_window(self):
        self._refresh_analytics_state(getattr(self, "_analytics_win_state", None))

    def _refresh_analytics_state(self, state):
        if not state:
            return
        try:
            if not state["container"].winfo_exists():
                return
            start = datetime.strptime(state["start"].get().strip(), "%d.%m.%Y").strftime("%Y-%m-%d")
            end = datetime.strptime(state["end"].get().strip(), "%d.%m.%Y").strftime("%Y-%m-%d")
            if start > end:
                raise ValueError

            conn = self.db.connection
            totals = conn.execute("""
                SELECT COUNT(*) AS checks_count,
                       COALESCE(SUM(total), 0) AS revenue,
                       COALESCE(AVG(total), 0) AS average_check,
                       MIN(total) AS min_check,
                       MAX(total) AS max_check,
                       COALESCE(SUM(discount), 0) AS discounts
                FROM sales WHERE date(sale_date) BETWEEN ? AND ?
            """, (start, end)).fetchone()

            def money(value):
                return f"{(value or 0):,.0f} ₸".replace(",", " ")

            state["kpis"]["revenue"].config(text=money(totals["revenue"]))
            state["kpis"]["count"].config(text=str(totals["checks_count"]))
            state["kpis"]["average"].config(text=money(totals["average_check"]))
            state["kpis"]["minimum"].config(text=money(totals["min_check"]))
            state["kpis"]["maximum"].config(text=money(totals["max_check"]))
            state["kpis"]["discount"].config(text=money(totals["discounts"]))

            doctors = conn.execute("""
                SELECT doctor_name, COUNT(*) AS checks_count,
                       COALESCE(SUM(total), 0) AS revenue
                FROM sales WHERE date(sale_date) BETWEEN ? AND ?
                GROUP BY doctor_name ORDER BY revenue DESC
            """, (start, end)).fetchall()
            services = conn.execute("""
                SELECT si.service_name, SUM(si.quantity) AS qty,
                       COALESCE(SUM(si.amount), 0) AS revenue
                FROM sale_items si JOIN sales s ON s.id=si.sale_id
                WHERE date(s.sale_date) BETWEEN ? AND ?
                GROUP BY si.service_name ORDER BY qty DESC, revenue DESC
            """, (start, end)).fetchall()
            categories = conn.execute("""
                SELECT COALESCE(NULLIF(s.category, ''), 'Без категории') AS category,
                       SUM(si.quantity) AS qty,
                       COALESCE(SUM(si.amount), 0) AS revenue
                FROM sale_items si
                JOIN sales sa ON sa.id=si.sale_id
                LEFT JOIN services s ON s.name=si.service_name
                WHERE date(sa.sale_date) BETWEEN ? AND ?
                GROUP BY COALESCE(NULLIF(s.category, ''), 'Без категории')
                ORDER BY revenue DESC, qty DESC
            """, (start, end)).fetchall()
            daily = conn.execute("""
                SELECT date(sale_date) AS dt, COALESCE(SUM(total), 0) AS revenue, COUNT(*) AS cnt
                FROM sales WHERE date(sale_date) BETWEEN ? AND ?
                GROUP BY date(sale_date) ORDER BY dt
            """, (start, end)).fetchall()
            intraday = conn.execute("""
                SELECT strftime('%H:%M', sale_date) AS tm, total
                FROM sales WHERE date(sale_date) BETWEEN ? AND ?
                ORDER BY sale_date, id
            """, (start, end)).fetchall()

            for tree in (state["doc_tree"], state["srv_tree"], state["cat_tree"]):
                for item in tree.get_children():
                    tree.delete(item)
            for i, row in enumerate(doctors, 1):
                state["doc_tree"].insert("", "end", values=(
                    i, row["doctor_name"], row["checks_count"], money(row["revenue"])
                ))
            for i, row in enumerate(services, 1):
                state["srv_tree"].insert("", "end", values=(
                    i, row["service_name"], row["qty"], money(row["revenue"])
                ))
            for i, row in enumerate(categories, 1):
                state["cat_tree"].insert("", "end", values=(
                    i, row["category"], row["qty"], money(row["revenue"])
                ))

            self.draw_analytics_charts(doctors, services, categories, daily, intraday, state=state)
            if not totals["checks_count"]:
                state["chart_msg"].config(
                    text="За выбранный период оплаченных чеков нет. После оформления оплаты в разделе «Касса» графики и KPI обновятся автоматически."
                )
            else:
                status = (
                    f"Период: {datetime.strptime(start, '%Y-%m-%d').strftime('%d.%m.%Y')} — "
                    f"{datetime.strptime(end, '%Y-%m-%d').strftime('%d.%m.%Y')}   |   "
                    f"Оплаченных чеков: {totals['checks_count']}   |   "
                    f"Общая выручка: {money(totals['revenue'])}"
                )
                if Figure is None:
                    status += "   |   Для диаграмм установите: python -m pip install matplotlib"
                state["chart_msg"].config(text=status)
        except ValueError:
            messagebox.showerror(
                "Неверный период", "Введите даты в формате ДД.ММ.ГГГГ и проверьте их порядок.",
                parent=state["parent_win"]
            )
        except sqlite3.Error as exc:
            messagebox.showerror("Ошибка базы данных", str(exc), parent=state["parent_win"])
        except tk.TclError:
            return

    def draw_analytics_charts(self, doctors, services, categories=None, daily=None, intraday=None, state=None):
        st = state or getattr(self, "_analytics_win_state", None)
        if not st:
            return
        chart_frame = st["chart_frame"]
        chart_msg = st["chart_msg"]
        for widget in chart_frame.winfo_children():
            widget.destroy()
        if Figure is None or FigureCanvasTkAgg is None:
            chart_msg.config(
                text="Для отображения диаграмм установите Matplotlib:  python -m pip install matplotlib"
            )
            return

        fig = Figure(figsize=(11.2, 5.4), dpi=92, facecolor=WHITE)
        ax_line = fig.add_subplot(2, 2, 1)
        ax_bar = fig.add_subplot(2, 2, 2)
        ax_pie = fig.add_subplot(2, 2, 3)
        ax_top = fig.add_subplot(2, 2, 4)
        fig.subplots_adjust(left=0.07, right=0.96, top=0.92, bottom=0.11, hspace=0.45, wspace=0.34)

        palette = ["#b87550", "#604638", "#71866b", "#d49b72", "#8d6e63", "#a1887f", "#4e342e"]

        # 1. Линейный график: динамика выручки (по датам или накопленная по времени за день)
        if daily and len(daily) > 1:
            x_lbls = [r["dt"][5:] for r in daily]
            y_vals = [r["revenue"] / 1000.0 for r in daily]
            ax_line.plot(x_lbls, y_vals, marker="o", color=NAVY, linewidth=2.2)
            ax_line.fill_between(range(len(x_lbls)), y_vals, color=PALE, alpha=0.55)
            ax_line.set_title("Ежедневная выручка (тыс. ₸)", fontsize=10, fontweight="bold", color=NAVY)
            ax_line.tick_params(axis="x", labelsize=8)
        elif intraday:
            running = 0.0
            x_idx = list(range(1, len(intraday) + 1))
            y_cum = []
            for r in intraday:
                running += (r["total"] or 0)
                y_cum.append(running / 1000.0)
            ax_line.plot(x_idx, y_cum, marker="o", markersize=4, color=NAVY, linewidth=2)
            ax_line.fill_between(x_idx, y_cum, color=PALE, alpha=0.55)
            step = max(1, len(x_idx) // 6)
            ax_line.set_xticks(x_idx[::step])
            ax_line.set_xticklabels([intraday[i - 1]["tm"] for i in x_idx[::step]], fontsize=8)
            ax_line.set_title("Накопленная выручка по времени оплат (тыс. ₸)", fontsize=10, fontweight="bold", color=NAVY)
        else:
            ax_line.text(0.5, 0.5, "Нет данных", ha="center", va="center", color=TEXT)
            ax_line.set_title("Динамика выручки", fontsize=10, fontweight="bold", color=NAVY)
            ax_line.set_xticks([]); ax_line.set_yticks([])
        ax_line.set_ylabel("тыс. ₸", fontsize=8, color=TEXT)
        ax_line.tick_params(axis="y", labelsize=8)
        ax_line.grid(True, linestyle="--", alpha=0.35)

        # 2. Столбчатая диаграмма: выручка по врачам
        if doctors:
            names = [r["doctor_name"].split()[0] for r in doctors[:7]]
            values = [(r["revenue"] or 0) / 1000.0 for r in doctors[:7]]
            bars = ax_bar.bar(names, values, color=ACCENT, edgecolor=NAVY, linewidth=0.6)
            ax_bar.set_title("Выручка по врачам (тыс. ₸)", fontsize=10, fontweight="bold", color=NAVY)
            ax_bar.set_ylabel("тыс. ₸", fontsize=8, color=TEXT)
            ax_bar.tick_params(axis="x", labelrotation=20, labelsize=8)
            ax_bar.tick_params(axis="y", labelsize=8)
            ax_bar.grid(axis="y", linestyle="--", alpha=0.35)
            top_v = max(values) if values else 1
            ax_bar.set_ylim(0, top_v * 1.18 if top_v > 0 else 1)
            for b, v in zip(bars, values):
                ax_bar.text(b.get_x() + b.get_width() / 2, b.get_height() + top_v * 0.03,
                            f"{v:.1f}", ha="center", va="bottom", fontsize=7.5, color=NAVY, fontweight="bold")
        else:
            ax_bar.text(0.5, 0.5, "Нет данных", ha="center", va="center", color=TEXT)
            ax_bar.set_title("Выручка по врачам", fontsize=10, fontweight="bold", color=NAVY)
            ax_bar.set_xticks([]); ax_bar.set_yticks([])

        # 3. Круговая диаграмма: выручка по категориям
        cats = categories or []
        if cats and sum((r["revenue"] or 0) for r in cats) > 0:
            top_cats = cats[:5]
            other_rev = sum((r["revenue"] or 0) for r in cats[5:])
            c_labels = [r["category"] for r in top_cats]
            c_vals = [r["revenue"] or 0 for r in top_cats]
            if other_rev > 0:
                c_labels.append("Прочие")
                c_vals.append(other_rev)
            ax_pie.pie(
                c_vals, labels=c_labels, autopct="%1.0f%%", startangle=140,
                colors=palette[:len(c_vals)], textprops={"fontsize": 8, "color": TEXT}
            )
            ax_pie.set_title("Выручка по категориям услуг", fontsize=10, fontweight="bold", color=NAVY)
        else:
            ax_pie.text(0.5, 0.5, "Нет данных", ha="center", va="center", color=TEXT)
            ax_pie.set_title("Выручка по категориям услуг", fontsize=10, fontweight="bold", color=NAVY)
            ax_pie.set_xticks([]); ax_pie.set_yticks([])

        # 4. Горизонтальная столбчатая: популярность услуг (Топ-7)
        if services:
            top_srv = list(reversed(services[:7]))
            s_names = [(r["service_name"][:22] + "..") if len(r["service_name"]) > 24 else r["service_name"] for r in top_srv]
            s_qty = [r["qty"] or 0 for r in top_srv]
            hbars = ax_top.barh(s_names, s_qty, color=GREEN, edgecolor=NAVY, linewidth=0.5)
            ax_top.set_title("Популярность услуг (Топ-7, приёмов)", fontsize=10, fontweight="bold", color=NAVY)
            ax_top.tick_params(axis="both", labelsize=7.5)
            ax_top.grid(axis="x", linestyle="--", alpha=0.35)
            max_q = max(s_qty) if s_qty else 1
            ax_top.set_xlim(0, max_q * 1.18 if max_q > 0 else 1)
            for b, q in zip(hbars, s_qty):
                ax_top.text(b.get_width() + max_q * 0.02, b.get_y() + b.get_height() / 2,
                            f"{q}", va="center", ha="left", fontsize=7.5, color=NAVY, fontweight="bold")
        else:
            ax_top.text(0.5, 0.5, "Нет данных", ha="center", va="center", color=TEXT)
            ax_top.set_title("Популярность услуг", fontsize=10, fontweight="bold", color=NAVY)
            ax_top.set_xticks([]); ax_top.set_yticks([])

        fig.tight_layout(pad=1.1)
        canvas = FigureCanvasTkAgg(fig, master=chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        st["canvas"] = canvas

    # =================================================
    # 16. О ПРОГРАММЕ И ВЫХОД
    # =================================================

    def build_about_tab(self):
        tab = self.add_tab("О программе")

        tk.Label(
            tab,
            text="ALEM — больница, где забота рядом",
            bg=BG, fg=NAVY,
            font=("Arial", 21, "bold")
        ).pack(pady=30)

        description = (
            "Информационная система больницы ALEM.\n\n"
            "Программа предназначена для автоматизации "
            "основных процессов медицинского учреждения.\n\n"
            "Возможности системы:\n"
            "• регистрация и поиск пациентов;\n"
            "• запись пациентов к специалистам;\n"
            "• управление медицинскими услугами;\n"
            "• управление категориями;\n"
            "• касса и оформление оплаты;\n"
            "• электронные чеки и история продаж;\n"
            "• управление пользователями и ролями;\n"
            "• личный кабинет;\n"
            "• аналитика выручки и востребованности услуг.\n\n"
            "Стоимость приёма терапевта — 5 000 тенге.\n"
            "Для каждого специалиста создана отдельная учётная запись.\n\n"
            "База данных: hospital_ru.db"
        )

        tk.Label(
            tab, text=description,
            bg=BG, fg=TEXT,
            justify="left",
            font=("Arial", 12),
            wraplength=850
        ).pack(anchor="w", padx=55)

    def logout(self):
        self.current_user = None
        self.cart = []
        self.show_login()

    def on_close(self):
        self.db.close()
        self.root.destroy()


# =====================================================
# ЗАПУСК ПРОГРАММЫ
# =====================================================

def main():
    root = tk.Tk()
    app = HospitalApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
