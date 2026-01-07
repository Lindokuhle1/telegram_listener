import sqlite3

conn = sqlite3.connect("battery_alerts.db")
cursor = conn.cursor()

cursor.executescript("""
CREATE TABLE IF NOT EXISTS Devices (
    DeviceId INTEGER PRIMARY KEY AUTOINCREMENT,
    SerialNumber TEXT UNIQUE NOT NULL,
    EndUser TEXT
);

CREATE TABLE IF NOT EXISTS FaultTypes (
    FaultTypeId INTEGER PRIMARY KEY AUTOINCREMENT,
    FaultName TEXT UNIQUE NOT NULL,
    Severity TEXT
);

CREATE TABLE IF NOT EXISTS Alerts (
    AlertId INTEGER PRIMARY KEY AUTOINCREMENT,
    DeviceId INTEGER NOT NULL,
    FaultTypeId INTEGER NOT NULL,
    Status TEXT NOT NULL,
    OccurredAt DATETIME NOT NULL,
    ClearedAt DATETIME,
    ReOccurrenceCount INTEGER DEFAULT 1,
    JobCardNumber TEXT,
    Reference TEXT,
    Notes TEXT,
    FOREIGN KEY (DeviceId) REFERENCES Devices(DeviceId),
    FOREIGN KEY (FaultTypeId) REFERENCES FaultTypes(FaultTypeId)
);
""")

conn.commit()
conn.close()

print("SQLite database created successfully")
