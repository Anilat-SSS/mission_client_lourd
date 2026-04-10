import tkinter as tk
from tkinter import simpledialog, messagebox
import mysql.connector
import threading
import time

# ─────────────────────────────
# CONFIG BDD
# ─────────────────────────────

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 1545,
    "user": "root",
    "password": "root",
    "database": "client_lourd_overlay"
}

def db():
    return mysql.connector.connect(**DB_CONFIG)

# ─────────────────────────────
# AUTH VOUCHER
# ─────────────────────────────

def auth_voucher(voucher):
    conn = db()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT r.id, r.user_id, r.temps_secondes, r.voucher, u.username
        FROM framework_cybergamecafe_reservation r
        JOIN auth_user u ON u.id = r.user_id
        WHERE r.voucher = %s
        LIMIT 1
    """, (voucher,))

    user = cur.fetchone()
    conn.close()
    return user

# ─────────────────────────────
# GET TOTAL TIME
# ─────────────────────────────

def get_total_time(user_id):
    conn = db()
    cur = conn.cursor()

    cur.execute("""
        SELECT COALESCE(SUM(temps_secondes),0)
        FROM framework_cybergamecafe_reservation
        WHERE user_id=%s
    """, (user_id,))

    t = cur.fetchone()[0]
    conn.close()
    return t

# ─────────────────────────────
# DECREMENT DB (1 sec)
# ─────────────────────────────

def decrement_db(user_id):
    conn = db()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT id, temps_secondes
        FROM framework_cybergamecafe_reservation
        WHERE user_id=%s AND temps_secondes > 0
        ORDER BY id ASC
        LIMIT 1
    """, (user_id,))

    row = cur.fetchone()

    if not row:
        conn.close()
        return 0

    new_time = max(0, row["temps_secondes"] - 1)

    cur.execute("""
        UPDATE framework_cybergamecafe_reservation
        SET temps_secondes=%s
        WHERE id=%s
    """, (new_time, row["id"]))

    conn.commit()
    conn.close()

    return get_total_time(user_id)

# ─────────────────────────────
# ADD TIME
# ─────────────────────────────

def add_time(user_id, seconds):
    conn = db()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO framework_cybergamecafe_reservation
        (user_id, motif, temps_secondes, voucher)
        VALUES (%s, %s, %s, %s)
    """, (user_id, "ajout temps", seconds, None))

    conn.commit()
    conn.close()

# ─────────────────────────────
# FORMAT TIMER
# ─────────────────────────────

def format_time(sec):
    try:
        sec = int(sec)
    except:
        sec = 0

    if sec < 0:
        sec = 0

    return f"{sec//60:02d}:{sec%60:02d}"

# ─────────────────────────────
# LOGIN WINDOW
# ─────────────────────────────

class LoginWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Login Voucher")
        self.root.geometry("300x160")
        self.root.resizable(False, False)

        tk.Label(self.root, text="Entrer voucher").pack(pady=10)

        self.entry = tk.Entry(self.root, width=30)
        self.entry.pack()

        tk.Button(self.root, text="Connexion", command=self.login).pack(pady=10)

    def login(self):
        voucher = self.entry.get().strip()

        user = auth_voucher(voucher)

        if user:
            self.root.destroy()
            Overlay(user).run()
        else:
            messagebox.showerror("Erreur", "Voucher invalide")

    def run(self):
        self.root.mainloop()

# ─────────────────────────────
# OVERLAY (TIMER VISUEL OK)
# ─────────────────────────────

class Overlay:
    def __init__(self, user):
        self.user_id = user["user_id"]
        self.username = user["username"]

        self.root = tk.Tk()
        self.root.title("Overlay Session")
        self.root.geometry("280x180")
        self.root.attributes("-topmost", True)

        self.time_left = get_total_time(self.user_id)

        self.var = tk.StringVar(value=format_time(self.time_left))

        tk.Label(self.root, text=f"User: {self.username}").pack(pady=5)

        self.label = tk.Label(self.root, textvariable=self.var, font=("Arial", 28, "bold"))
        self.label.pack(pady=10)

        tk.Button(self.root, text="+ Ajouter temps", command=self.add_time).pack(pady=5)

        self.running = True

        # 2 threads séparés (IMPORTANT POUR FLUIDITÉ)
        threading.Thread(target=self.timer_db_loop, daemon=True).start()
        threading.Thread(target=self.ui_loop, daemon=True).start()

    # ───────── BACKEND TIMER ─────────

    def timer_db_loop(self):
        while self.running:
            time.sleep(1)

            self.time_left = decrement_db(self.user_id)

            if self.time_left <= 0:
                self.running = False
                self.root.after(0, self.end_session)
                break

    # ───────── UI UPDATE (FLUIDE) ─────────

    def ui_loop(self):
        while self.running:
            time.sleep(0.2)
            self.root.after(0, lambda: self.var.set(format_time(self.time_left)))

    # ───────── ADD TIME ─────────

    def add_time(self):
        m = simpledialog.askinteger("Temps", "Minutes à ajouter")
        if m:
            add_time(self.user_id, m * 60)

    # ───────── END SESSION ─────────

    def end_session(self):
        messagebox.showwarning("Fin", "Temps écoulé")
        self.root.destroy()
        LoginWindow().run()

    def run(self):
        self.root.mainloop()

# ─────────────────────────────
# START
# ─────────────────────────────

if __name__ == "__main__":
    LoginWindow().run()