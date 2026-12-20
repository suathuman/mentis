import sqlite3


def connect(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS leads (id INTEGER PRIMARY KEY, email TEXT UNIQUE, company TEXT, status TEXT, crm_id TEXT)")
    c.commit()
    return c
