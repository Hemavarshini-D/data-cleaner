import os
import shutil
import time
import json
import stat
import datetime
import re
from .db import get_db_connection

CATEGORIES = {
    'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp', '.ico'],
    'Videos': ['.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.m4v'],
    'PDF_Files': ['.pdf'],
    'DOC_Files': ['.doc', '.docx', '.rtf', '.odt'],
    'TXT_Files': ['.txt'],
    'CSV_Files': ['.csv'],
    'Excel_Files': ['.xls', '.xlsx', '.ods'],
    'PPT_Files': ['.ppt', '.pptx', '.odp'],
    'C_Files': ['.c', '.h'],
    'CPP_Files': ['.cpp', '.cc', '.cxx', '.hpp', '.hxx'],
    'Python_Files': ['.py', '.pyw', '.ipynb'],
    'HTML_Files': ['.html', '.htm', '.xhtml'],
    'CSS_Files': ['.css', '.scss', '.sass'],
    'JS_Files': ['.js', '.jsx', '.ts', '.tsx'],
    'JSON_Files': ['.json'],
    'ASM_Files': ['.asm', '.s'],
    'BIN_Files': ['.bin', '.dat', '.iso'],
    'EXE_Files': ['.exe', '.msi', '.bat', '.cmd'],
    'DLL_Files': ['.dll', '.sys', '.so'],
    'Archives': ['.zip', '.rar', '.tar', '.gz', '.7z', '.bz2'],
    'Audio': ['.mp3', '.wav', '.ogg', '.flac', '.aac', '.m4a']
}

def get_category(filename):
    ext = os.path.splitext(filename)[1].lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return 'Others'

def is_folder_sorted(folder_path):
    if not os.path.exists(folder_path):
        return False
    try:
        subdirs = [d for d in os.listdir(folder_path) if os.path.isdir(os.path.join(folder_path, d))]
        sorted_folder_names = set(CATEGORIES.keys())
        sorted_folder_names.update(['Others', 'Duplicates', 'WhatsApp_Images'])
        date_pattern = re.compile(r'^\d{4}-\d{2}-\d{2}$')
        for d in subdirs:
            if d in sorted_folder_names or date_pattern.match(d):
                return True
        return False
    except:
        return False

def sort_files(folder_path, user_id):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    start_time = time.time()
    files_sorted = 0
    category_counts = {}
    history = []
    
    for item in os.listdir(folder_path):
        item_path = os.path.join(folder_path, item)
        if os.path.isfile(item_path):
            try:
                mtime = os.path.getmtime(item_path)
                dt_object = datetime.datetime.fromtimestamp(mtime)
                cat = dt_object.strftime('%Y-%m-%d')
            except Exception:
                cat = 'Unknown_Date'
            
            dest_folder = os.path.join(folder_path, cat)
            
            # Create folder only when needed
            if not os.path.exists(dest_folder):
                os.makedirs(dest_folder)
            
            dest_path = os.path.join(dest_folder, item)
            
            # Handle name collisions
            counter = 1
            name, ext = os.path.splitext(item)
            while os.path.exists(dest_path):
                dest_path = os.path.join(dest_folder, f"{name}_{counter}{ext}")
                counter += 1
            
            try:
                shutil.move(item_path, dest_path)
                history.append((item_path, dest_path))
                files_sorted += 1
                category_counts[cat] = category_counts.get(cat, 0) + 1
            except Exception as e:
                pass

    end_time = time.time()
    time_taken = round(end_time - start_time, 2)
    
    # Save to db
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO jobs (user_id, task_type, files_processed, time_taken, details)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, 'sort', files_sorted, time_taken, json.dumps(category_counts)))
    job_id = c.lastrowid
    
    if history:
        # Batch insert history for better performance and less locking
        c.executemany('INSERT INTO sort_history (user_id, job_id, original_path, new_path) VALUES (?, ?, ?, ?)',
                      [(user_id, job_id, orig, new) for orig, new in history])
                  
    conn.commit()
    conn.close()
    
    return {
        'files_sorted': files_sorted,
        'time_taken': time_taken,
        'categories': category_counts,
        'job_id': job_id
    }

def desort_files(job_id, user_id):
    conn = get_db_connection()
    c = conn.cursor()
    
    # verify job belongs to user
    c.execute('SELECT * FROM jobs WHERE id = ? AND user_id = ?', (job_id, user_id))
    if not c.fetchone():
        raise Exception("Job not found or access denied.")
        
    c.execute('SELECT id, original_path, new_path FROM sort_history WHERE job_id = ?', (job_id,))
    rows = c.fetchall()
    
    restored = 0
    for row in rows:
        hist_id, orig, new = row['id'], row['original_path'], row['new_path']
        if os.path.exists(new):
            # ensure original directory exists
            orig_dir = os.path.dirname(orig)
            if orig_dir and not os.path.exists(orig_dir):
                os.makedirs(orig_dir)
            try:
                shutil.move(new, orig)
                restored += 1
                # Remove from history
                c.execute('DELETE FROM sort_history WHERE id = ?', (hist_id,))
            except:
                pass
                
    conn.commit()
    conn.close()
    return restored

def desort_folder(folder_path):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    restored_count = 0
    # Collect all files from all subdirectories
    files_to_move = []
    
    for root, dirs, files in os.walk(folder_path):
        # Skip the root path itself
        if root == folder_path:
            continue
            
        for f in files:
            files_to_move.append(os.path.join(root, f))
            
    # Move each file back to the main folder
    for file_path in files_to_move:
        filename = os.path.basename(file_path)
        dest_path = os.path.join(folder_path, filename)
        
        # Handle name collisions
        counter = 1
        name, ext = os.path.splitext(filename)
        while os.path.exists(dest_path):
            dest_path = os.path.join(folder_path, f"{name}_{counter}{ext}")
            counter += 1
        
        try:
            shutil.move(file_path, dest_path)
            restored_count += 1
        except Exception as e:
            print(f"Error moving {filename}: {e}")
            
    # After moving all files, recursively remove all empty folders
    # Walking with topdown=False ensures we delete nested empty folders before their parents
    for root, dirs, files in os.walk(folder_path, topdown=False):
        for name in dirs:
            dir_path = os.path.join(root, name)
            try:
                # Only remove if the directory is truly empty
                if not os.listdir(dir_path):
                    os.rmdir(dir_path)
            except Exception as e:
                print(f"Error removing empty folder {name}: {e}")
                
    return restored_count

def remove_empty_folders(folder_path):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    removed_count = 0
    # System files that often make a folder appear empty in Explorer but not to Python
    IGNORE_FILES = {'desktop.ini', 'thumbs.db', '.ds_store'}
    
    # Walking with topdown=False ensures we delete nested empty folders before their parents
    for root, dirs, files in os.walk(folder_path, topdown=False):
        for name in dirs:
            dir_path = os.path.join(root, name)
            try:
                # Check if folder contains anything other than ignored system files
                all_items = os.listdir(dir_path)
                actual_content = [f for f in all_items if f.lower() not in IGNORE_FILES]
                
                if not actual_content:
                    # If it only contains ignored files, delete them first
                    for f in all_items:
                        file_path = os.path.join(dir_path, f)
                        try:
                            # Reset attributes to ensure we can delete the file
                            os.chmod(file_path, stat.S_IWRITE)
                            os.remove(file_path)
                        except:
                            pass
                    
                    # Reset folder attributes and remove
                    os.chmod(dir_path, stat.S_IWRITE)
                    os.rmdir(dir_path)
                    removed_count += 1
            except Exception as e:
                # Log the error but continue with other folders
                print(f"Skipping {dir_path}: {e}")
                
    return removed_count

def restore_folder_names(folder_path, user_id):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    conn = get_db_connection()
    # Set row factory to return dicts
    conn.row_factory = lambda cursor, row: dict(zip([col[0] for col in cursor.description], row))
    c = conn.cursor()
    
    # Find all history records where the new_path is inside this folder
    # We use a pattern that matches the folder path at the start
    folder_pattern = os.path.abspath(folder_path) + os.sep + '%'
    
    c.execute('''
        SELECT h.* FROM sort_history h
        JOIN jobs j ON h.job_id = j.id
        WHERE j.user_id = ? AND (h.new_path LIKE ? OR h.new_path = ?)
        ORDER BY h.id DESC
    ''', (user_id, folder_pattern, os.path.abspath(folder_path)))
    
    history = c.fetchall()
    restored = 0
    
    for item in history:
        new_p = item['new_path']
        orig_p = item['original_path']
        
        if os.path.exists(new_p):
            try:
                # Ensure the original parent directory exists
                parent = os.path.dirname(orig_p)
                if not os.path.exists(parent):
                    os.makedirs(parent, exist_ok=True)
                
                # If destination exists (maybe another file?), handle collision
                if os.path.exists(orig_p) and new_p != orig_p:
                    # Skip or rename? For undo, we usually want to overwrite if it's the same file
                    # but safety first: just move it.
                    pass
                
                shutil.move(new_p, orig_p)
                restored += 1
                
                # Delete the history record so we don't undo it again
                c.execute('DELETE FROM sort_history WHERE id = ?', (item['id'],))
            except Exception as e:
                print(f"Error restoring {new_p}: {e}")
                
    conn.commit()
    conn.close()
    return restored
