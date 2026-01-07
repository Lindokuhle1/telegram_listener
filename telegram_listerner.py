import sqlite3
import asyncio
from telethon import TelegramClient, events
from datetime import datetime
import re

# =========================
# TELEGRAM CONFIG
# =======================
api_id = 123456                 # <-- YOUR API ID
api_hash = "2hjbvd"       # <-- YOUR API HASH
group_name = ""  # EXACT name

DB_PATH = ""  #database name

# =========================
# DATABASE HELPERS
# =========================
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
    CREATE TABLE IF NOT EXISTS Alerts (
        AlertId INTEGER PRIMARY KEY AUTOINCREMENT,
        DeviceId INTEGER,
        Fault TEXT,
        Status TEXT,
        Timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        Source TEXT,
        FOREIGN KEY (DeviceId) REFERENCES Devices(DeviceId)
    )
    """)

    conn.commit()
    conn.close()
    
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
# PARSER (YOUR FORMAT)
# =========================
def parse_telegram_message(text):
    if not text:
        return None

    if text.startswith("CRITICAL FAULT"):
        status = "ACTIVE"
    elif text.startswith("FAULT CLEARED"):
        status = "CLEARED"
    else:
        return None

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) < 2:
        return None

    fault = lines[1].replace("!", "").strip()

    match = re.search(r"Device Name:\s*([A-Z0-9]+)", text)
    if not match:
        return None

    serial = match.group(1)

    return {
        "serial": serial,
        "fault": fault,
        "status": status
    }

# =========================
# ASYNC MAIN
# =========================
async def main():
    client = TelegramClient("telegram_session", api_id, api_hash)

    @client.on(events.NewMessage(chats=group_name))
    async def handler(event):
        data = parse_telegram_message(event.message.text)
        if not data:
            return

        device_id = get_or_create_device(data["serial"])
        fault_id = get_or_create_fault(data["fault"])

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
            (DeviceId, FaultTypeId, Status, OccurredAt, ReOccurrenceCount)
            VALUES (?,?,?,?,?)
        """, (
            device_id,
            fault_id,
            data["status"],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            reoccur
        ))

        conn.commit()
        conn.close()

        print(f"Imported | {data['status']} | {data['serial']} | {data['fault']}")

    print("Listening for Telegram alerts...")
    await client.start()
    await client.run_until_disconnected()

# =========================
# ENTRY POINT (FIX)
# =========================
if __name__ == "__main__":
    asyncio.run(main())
