import sqlite3, time

class DB:
    def __init__(self, path="flipfinder.db"):
        self.c = sqlite3.connect(path)
        self.c.execute("""CREATE TABLE IF NOT EXISTS seen(
            id TEXT PRIMARY KEY, source TEXT, title TEXT, price REAL, url TEXT,
            ts REAL, alerted INTEGER DEFAULT 0, est_value REAL, profit REAL)""")
        self.c.commit()

    def is_seen(self, lid):
        return self.c.execute("SELECT 1 FROM seen WHERE id=?", (lid,)).fetchone() is not None

    def save(self, l, alerted=False, est_value=None, profit=None):
        self.c.execute("INSERT OR REPLACE INTO seen VALUES(?,?,?,?,?,?,?,?,?)",
            (l["id"], l["source"], l["title"], l["price"], l["url"], time.time(),
             int(alerted), est_value, profit))
        self.c.commit()
