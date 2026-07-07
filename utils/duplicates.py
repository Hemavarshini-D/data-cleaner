import os
import time
import json
import shutil
import hashlib
from .db import get_db_connection

def get_file_hash(filepath):
    """Calculate MD5 hash of a file to identify unique content."""
    hasher = hashlib.md5()
    try:
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except:
        return None

def remove_duplicates(folder_path, user_id, mode='temporary'):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
        
    start_time = time.time()
    files_processed = 0
    removed_count = 0
    
    # Define backup folder
    backup_base = os.path.join(folder_path, 'Duplicates')
    if mode == 'temporary' and not os.path.exists(backup_base):
        os.makedirs(backup_base, exist_ok=True)

    # 1. Create Job Entry and get ID (short lock)
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO jobs (user_id, task_type, files_processed, time_taken, details)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, 'deduplicate', 0, 0, '{}'))
    job_id = c.lastrowid
    conn.commit()
    conn.close()
    
    history_to_insert = []
    hash_map = {}

    # 2. Scan and Process Files (no DB lock here)
    for root, dirs, files in os.walk(folder_path):
        if 'Duplicates' in root or '.git' in root or 'venv' in root:
            continue
            
        for f in files:
            files_processed += 1
            filepath = os.path.join(root, f)
            try:
                if os.path.getsize(filepath) == 0: continue
                f_hash = get_file_hash(filepath)
            except:
                continue
            
            if not f_hash: continue

            if f_hash not in hash_map:
                hash_map[f_hash] = filepath
            else:
                original_file = hash_map[f_hash]
                removed_count += 1
                
                try:
                    if mode == 'permanent':
                        os.remove(filepath)
                        # No history for permanent delete unless we add a separate table
                    else:
                        original_name = os.path.basename(original_file)
                        club_folder = os.path.join(backup_base, f"Dupes_of_{original_name}")
                        os.makedirs(club_folder, exist_ok=True)
                        
                        # Copy the original file into the folder for visual verification
                        ref_original_path = os.path.join(club_folder, f"ORIGINAL_{original_name}")
                        if not os.path.exists(ref_original_path):
                            try:
                                shutil.copy2(original_file, ref_original_path)
                            except:
                                pass
                        
                        dest_path = os.path.join(club_folder, f)
                        counter = 1
                        name, ext = os.path.splitext(f)
                        while os.path.exists(dest_path):
                            dest_path = os.path.join(club_folder, f"{name}_{counter}{ext}")
                            counter += 1
                            
                        shutil.move(filepath, dest_path)
                        # Queue for DB insert
                        history_to_insert.append((user_id, job_id, filepath, dest_path))
                except Exception as e:
                    print(f"Error processing {f}: {e}")

    # 3. Finalize Job and insert history (short lock)
    time_taken = round(time.time() - start_time, 2)
    conn = get_db_connection()
    c = conn.cursor()
    
    if history_to_insert:
        c.executemany('INSERT INTO dedupe_history (user_id, job_id, original_path, backup_path) VALUES (?, ?, ?, ?)',
                      history_to_insert)
        
    c.execute('UPDATE jobs SET files_processed = ?, time_taken = ?, details = ? WHERE id = ?',
              (removed_count, time_taken, json.dumps({'removed': removed_count, 'scanned': files_processed}), job_id))
    
    conn.commit()
    conn.close()
    
    return {'job_id': job_id, 'removed': removed_count, 'scanned': files_processed, 'time_taken': time_taken}

def restore_duplicates(job_id, user_id):
    conn = get_db_connection()
    history = conn.execute('SELECT * FROM dedupe_history WHERE job_id = ? AND user_id = ?', (job_id, user_id)).fetchall()
    
    restored_count = 0
    for row in history:
        try:
            if os.path.exists(row['backup_path']):
                os.makedirs(os.path.dirname(row['original_path']), exist_ok=True)
                shutil.move(row['backup_path'], row['original_path'])
                restored_count += 1
        except Exception:
            pass
            
    if restored_count > 0:
        conn.execute('DELETE FROM dedupe_history WHERE job_id = ?', (job_id,))
        conn.commit()
    
    conn.close()
    return restored_count

def restore_folder_duplicates(folder_path, user_id):
    conn = get_db_connection()
    history = conn.execute('SELECT * FROM dedupe_history WHERE user_id = ? AND original_path LIKE ?', (user_id, folder_path + '%')).fetchall()
    
    restored_count = 0
    for row in history:
        try:
            if os.path.exists(row['backup_path']):
                os.makedirs(os.path.dirname(row['original_path']), exist_ok=True)
                shutil.move(row['backup_path'], row['original_path'])
                restored_count += 1
                conn.execute('DELETE FROM dedupe_history WHERE id = ?', (row['id'],))
        except Exception:
            pass
            
    conn.commit()
    conn.close()
    return restored_count
