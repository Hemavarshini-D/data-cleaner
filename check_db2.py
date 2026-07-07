import sqlite3
import os

conn = sqlite3.connect('database.db')
c = conn.cursor()

folder_path = r"C:\Users\JEYANTH\OneDrive\Pictures\Screenshots\Images\Images"
folder_pattern = os.path.abspath(folder_path) + os.sep + '%'
print("Pattern:", folder_pattern)

c.execute('''
    SELECT count(*) FROM sort_history h
    JOIN jobs j ON h.job_id = j.id
    WHERE j.task_type = 'ai_process' AND (h.new_path LIKE ? OR h.new_path = ?)
''', (folder_pattern, os.path.abspath(folder_path)))
count = c.fetchone()[0]
print("Count with LIKE:", count)

c.execute('''
    SELECT count(*) FROM sort_history h
    JOIN jobs j ON h.job_id = j.id
    WHERE j.task_type = 'ai_process'
''')
total = c.fetchone()[0]
print("Total ai_process rows:", total)

c.execute('''
    SELECT h.new_path FROM sort_history h
    JOIN jobs j ON h.job_id = j.id
    WHERE j.task_type = 'ai_process'
    LIMIT 1
''')
first = c.fetchone()[0]
print("First path in DB:", first)

conn.close()
