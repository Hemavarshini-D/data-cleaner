import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()

c.execute("SELECT * FROM jobs WHERE task_type = 'ai_process'")
jobs = c.fetchall()
print(f"Total ai_process jobs: {len(jobs)}")

c.execute("SELECT id, original_path, new_path FROM sort_history WHERE job_id IN (SELECT id FROM jobs WHERE task_type = 'ai_process') LIMIT 10")
history = c.fetchall()
print("Sample ai_process history:")
for h in history:
    print(h)

conn.close()
