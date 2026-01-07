import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
import pandas as pd

# =========================
# DATABASE
# =========================
DB_PATH = "" #your database

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS Devices (
        DeviceId INTEGER PRIMARY KEY AUTOINCREMENT,
        SerialNumber TEXT UNIQUE
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS FaultTypes (
        FaultTypeId INTEGER PRIMARY KEY AUTOINCREMENT,
        FaultName TEXT UNIQUE
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS Alerts (
        AlertId INTEGER PRIMARY KEY AUTOINCREMENT,
        DeviceId INTEGER,
        FaultTypeId INTEGER,
        Status TEXT,
        OccurredAt TEXT,
        ReOccurrenceCount INTEGER,
        Notes TEXT,
        FOREIGN KEY(DeviceId) REFERENCES Devices(DeviceId),
        FOREIGN KEY(FaultTypeId) REFERENCES FaultTypes(FaultTypeId)
    )
    """)

    conn.commit()
    conn.close()

def ensure_notes_column():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute("ALTER TABLE Alerts ADD COLUMN Notes TEXT")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()

# =========================
# DATABASE HELPERS
# =========================
def get_or_create_device(serial):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT DeviceId FROM Devices WHERE SerialNumber=?", (serial,))
    row = c.fetchone()
    if row:
        conn.close()
        return row[0]
    c.execute("INSERT INTO Devices (SerialNumber) VALUES (?)", (serial,))
    conn.commit()
    did = c.lastrowid
    conn.close()
    return did

def get_or_create_fault(fault):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT FaultTypeId FROM FaultTypes WHERE FaultName=?", (fault,))
    row = c.fetchone()
    if row:
        conn.close()
        return row[0]
    c.execute("INSERT INTO FaultTypes (FaultName) VALUES (?)", (fault,))
    conn.commit()
    fid = c.lastrowid
    conn.close()
    return fid

# =========================
# ALERT LOGIC
# =========================
def add_alert():
    serial = serial_entry.get().strip()
    fault = fault_entry.get().strip()
    status = status_var.get()
    notes = notes_text.get("1.0", tk.END).strip()

    if not serial or not fault:
        messagebox.showerror("Error", "Serial and Fault are required")
        return

    device_id = get_or_create_device(serial)
    fault_id = get_or_create_fault(fault)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        SELECT ReOccurrenceCount
        FROM Alerts
        WHERE DeviceId=? AND FaultTypeId=?
        ORDER BY AlertId DESC LIMIT 1
    """, (device_id, fault_id))

    row = c.fetchone()
    reoccur = row[0] + 1 if row else 1

    c.execute("""
        INSERT INTO Alerts
        (DeviceId, FaultTypeId, Status, OccurredAt, ReOccurrenceCount, Notes)
        VALUES (?,?,?,?,?,?)
    """, (
        device_id,
        fault_id,
        status,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        reoccur,
        notes
    ))

    conn.commit()
    conn.close()

    notes_text.delete("1.0", tk.END)
    load_all_alerts()
    messagebox.showinfo("Saved", "Alert added successfully")

# =========================
# TABLE LOADERS
# =========================
def clear_table():
    for row in tree.get_children():
        tree.delete(row)

def reset_columns():
    cols = ("Serial", "Fault", "ReOccurrence", "Status", "Last Occurred", "Notes")
    tree["columns"] = cols
    for col in cols:
        tree.heading(col, text=col)
        tree.column(col, width=150)

def load_all_alerts():
    clear_table()
    reset_columns()

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        SELECT d.SerialNumber, f.FaultName,
               a.ReOccurrenceCount, a.Status,
               a.OccurredAt, a.Notes
        FROM Alerts a
        JOIN Devices d ON a.DeviceId=d.DeviceId
        JOIN FaultTypes f ON a.FaultTypeId=f.FaultTypeId
        ORDER BY a.AlertId DESC
    """)

    for r in c.fetchall():
        tag = "red" if r[3] == "ACTIVE" else "green"
        tree.insert("", tk.END, values=r, tags=(tag,))

    conn.close()

def load_reoccurring():
    clear_table()
    reset_columns()
    serial_filter = reoccur_filter.get().strip()

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    query = """
        SELECT d.SerialNumber, f.FaultName,
               a.ReOccurrenceCount, a.Status,
               a.OccurredAt, a.Notes
        FROM Alerts a
        JOIN Devices d ON a.DeviceId=d.DeviceId
        JOIN FaultTypes f ON a.FaultTypeId=f.FaultTypeId
        WHERE a.ReOccurrenceCount > 1
          AND a.AlertId = (
              SELECT MAX(a2.AlertId)
              FROM Alerts a2
              WHERE a2.DeviceId=a.DeviceId
                AND a2.FaultTypeId=a.FaultTypeId
          )
    """

    params = []
    if serial_filter:
        query += " AND d.SerialNumber LIKE ?"
        params.append(f"%{serial_filter}%")

    query += " ORDER BY a.ReOccurrenceCount DESC"

    c.execute(query, params)

    for r in c.fetchall():
        tag = "red" if r[3] == "ACTIVE" else "green"
        tree.insert("", tk.END, values=r, tags=(tag,))

    conn.close()

def load_multi_alerts():
    clear_table()
    tree["columns"] = ("Serial", "AlertCount")

    tree.heading("Serial", text="Serial")
    tree.heading("AlertCount", text="Alert Count")
    tree.column("Serial", width=250)
    tree.column("AlertCount", width=150)

    serial_filter = multi_filter.get().strip()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    query = """
        SELECT d.SerialNumber, COUNT(*) as AlertCount
        FROM Alerts a
        JOIN Devices d ON a.DeviceId=d.DeviceId
        GROUP BY d.SerialNumber
        HAVING COUNT(*) > 1
    """

    params = []
    if serial_filter:
        query = f"SELECT * FROM ({query}) WHERE SerialNumber LIKE ?"
        params.append(f"%{serial_filter}%")

    c.execute(query, params)

    for r in c.fetchall():
        tree.insert("", tk.END, values=r)

    conn.close()

# =========================
# EXPORT
# =========================
def export_excel():
    path = filedialog.asksaveasfilename(
        defaultextension=".xlsx",
        filetypes=[("Excel Files", "*.xlsx")]
    )
    if not path:
        return

    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("""
        SELECT d.SerialNumber, f.FaultName,
               a.ReOccurrenceCount, a.Status,
               a.OccurredAt, a.Notes
        FROM Alerts a
        JOIN Devices d ON a.DeviceId=d.DeviceId
        JOIN FaultTypes f ON a.FaultTypeId=f.FaultTypeId
    """, conn)
    conn.close()

    df.to_excel(path, index=False)
    messagebox.showinfo("Exported", "Excel file saved successfully")

# =========================
# UI
# =========================
init_db()
ensure_notes_column()

root = tk.Tk()
root.title("Battery Alert Manager")
root.geometry("1100x650")

# Entry Form
form = tk.Frame(root)
form.pack(pady=5)

tk.Label(form, text="Serial").grid(row=0, column=0)
serial_entry = tk.Entry(form, width=20)
serial_entry.grid(row=0, column=1)

tk.Label(form, text="Fault").grid(row=0, column=2)
fault_entry = tk.Entry(form, width=20)
fault_entry.grid(row=0, column=3)

status_var = tk.StringVar(value="ACTIVE")
ttk.Combobox(
    form, textvariable=status_var,
    values=["ACTIVE", "CLEARED"], width=12
).grid(row=0, column=4)

tk.Button(form, text="Add Alert", command=add_alert)\
    .grid(row=0, column=5, padx=5)

tk.Label(form, text="Notes").grid(row=1, column=0, sticky="w")
notes_text = tk.Text(form, height=2, width=80)
notes_text.grid(row=1, column=1, columnspan=5, pady=5)

# Dashboard
dash = tk.Frame(root)
dash.pack(pady=5)

tk.Button(dash, text="All Alerts", command=load_all_alerts)\
    .grid(row=0, column=0, padx=5)

tk.Label(dash, text="Reoccur Filter").grid(row=0, column=1)
reoccur_filter = tk.Entry(dash, width=15)
reoccur_filter.grid(row=0, column=2)

tk.Button(
    dash, text="View Re-Occurrences",
    bg="purple", fg="white",
    command=load_reoccurring
).grid(row=0, column=3, padx=5)

tk.Label(dash, text="Multi-Alert Filter").grid(row=0, column=4)
multi_filter = tk.Entry(dash, width=15)
multi_filter.grid(row=0, column=5)

tk.Button(
    dash, text="Show Multi-Alert Batteries",
    bg="orange", fg="white",
    command=load_multi_alerts
).grid(row=0, column=6, padx=5)

tk.Button(dash, text="Export Excel", command=export_excel)\
    .grid(row=0, column=7, padx=5)

# Table
cols = ("Serial", "Fault", "ReOccurrence", "Status", "Last Occurred", "Notes")
tree = ttk.Treeview(root, columns=cols, show="headings")

for c in cols:
    tree.heading(c, text=c)
    tree.column(c, width=160)

tree.tag_configure("red", background="#ffb3b3")
tree.tag_configure("green", background="#b3ffb3")

tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

load_all_alerts()
root.mainloop()
