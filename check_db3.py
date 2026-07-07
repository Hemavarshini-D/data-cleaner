import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()

c.execute("SELECT id, task_type, timestamp FROM jobs")
jobs = c.fetchall()
print("All jobs:")
for j in jobs:
    print(j)

conn.close()
