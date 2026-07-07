import os
import time
import json
import shutil
import subprocess
import stat
import concurrent.futures
from PIL import Image
import pytesseract
from .db import get_db_connection

# Automatically try to find Tesseract on Windows
def find_tesseract():
    common_paths = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Users\\' + os.getlogin() + r'\AppData\Local\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe'
    ]
    for path in common_paths:
        if os.path.exists(path):
            return path
    return "tesseract" # Fallback to PATH

tesseract_path = find_tesseract()
pytesseract.pytesseract.tesseract_cmd = tesseract_path

# Verify on startup
try:
    v = pytesseract.get_tesseract_version()
    print(f"--- AI Vision Module Initialized (Tesseract v{v}) ---")
except:
    print("--- AI Vision Module Initialized (Tesseract NOT FOUND) ---")

def sanitize_filename(name):
    return "".join([c if c.isalnum() else "_" for c in name]).strip("_")[:50]

def process_file_logic(filepath, movies_dir, tesseract_available):
    ext = os.path.splitext(filepath)[1].lower()
    res = {'renamed': 0, 'moved': 0, 'error': 0, 'history': []}
    original_path = filepath
    
    # 1. Large Media Cloud Sorting (> 50MB)
    video_exts = ['.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm']
    if ext in video_exts:
        try:
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            if size_mb > 50:
                dest_path = os.path.join(movies_dir, os.path.basename(filepath))
                if not os.path.exists(dest_path):
                    shutil.move(filepath, dest_path)
                    res['moved'] = 1
                    res['history'].append((original_path, dest_path))
                    filepath = dest_path 
        except:
            pass
    
    # 2. Advanced Vision OCR (Reading image content)
    if tesseract_available and ext in ['.png', '.jpg', '.jpeg', '.bmp', '.tiff']:
        try:
            with Image.open(filepath) as img:
                if img.width > 1000:
                    ratio = 1000 / float(img.width)
                    new_height = int(float(img.height) * ratio)
                    img = img.resize((1000, new_height), Image.Resampling.NEAREST)
                
                img = img.convert('L')
                
                text = pytesseract.image_to_string(img, timeout=5, config='--psm 3 --oem 3').strip()
                if text:
                    words = [w for w in text.split() if len(w) > 2]
                    if len(words) >= 2:
                        new_name_base = sanitize_filename("_".join(words[:4]))
                        if new_name_base:
                            new_name = f"{new_name_base}{ext}"
                            new_dir = os.path.dirname(filepath)
                            new_path = os.path.join(new_dir, new_name)
                            
                            counter = 1
                            while os.path.exists(new_path):
                                new_path = os.path.join(new_dir, f"{new_name_base}_{counter}{ext}")
                                counter += 1
                            
                            if filepath != new_path:
                                os.rename(filepath, new_path)
                                res['renamed'] = 1
                                # If it was already moved to Large_Media, original_path was different
                                # But we want to track the total change from start to finish
                                res['history'].append((filepath, new_path))
        except Exception:
            res['error'] = 1
            
    return res

def ai_process_files(folder_path, user_id):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    start_time = time.time()
    processed_count = 0
    renamed_count = 0
    movies_moved = 0
    ocr_errors = 0
    total_history = []
    
    movies_dir = os.path.join(folder_path, 'Large_Media')
    if not os.path.exists(movies_dir):
        os.makedirs(movies_dir)

    tesseract_available = True
    try:
        pytesseract.get_tesseract_version()
    except:
        tesseract_available = False

    all_files = []
    for root, _, files in os.walk(folder_path):
        if root == movies_dir: continue
        for f in files:
            all_files.append(os.path.join(root, f))
            
    processed_count = len(all_files)

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        futures = [executor.submit(process_file_logic, f, movies_dir, tesseract_available) for f in all_files]
        for future in concurrent.futures.as_completed(futures):
            try:
                res = future.result()
                renamed_count += res['renamed']
                movies_moved += res['moved']
                ocr_errors += res['error']
                total_history.extend(res['history'])
            except:
                pass

    time_taken = round(time.time() - start_time, 2)
    
    conn = get_db_connection()
    c = conn.cursor()
    details = {
        'renamed': renamed_count, 
        'movies_moved': movies_moved, 
        'ocr_status': 'Active' if tesseract_available else 'Tesseract Not Found',
        'errors': ocr_errors
    }
    c.execute('''
        INSERT INTO jobs (user_id, task_type, files_processed, time_taken, details)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, 'ai_process', processed_count, time_taken, json.dumps(details)))
    job_id = c.lastrowid
    
    if total_history:
        # Batch insert history for better performance and less locking
        c.executemany('INSERT INTO sort_history (user_id, job_id, original_path, new_path) VALUES (?, ?, ?, ?)',
                      [(user_id, job_id, orig, new) for orig, new in total_history])
                  
    conn.commit()
    conn.close()

    return {
        'processed': processed_count,
        'renamed': renamed_count,
        'movies_moved': movies_moved,
        'time_taken': time_taken,
        'ocr_status': details['ocr_status'],
        'job_id': job_id
    }

def restore_ai_names(folder_path, user_id):
    if not os.path.exists(folder_path):
        raise ValueError("Invalid directory path.")
    
    conn = get_db_connection()
    conn.row_factory = lambda cursor, row: dict(zip([col[0] for col in cursor.description], row))
    c = conn.cursor()
    
    folder_pattern = os.path.abspath(folder_path) + os.sep + '%'
    
    c.execute('''
        SELECT h.* FROM sort_history h
        JOIN jobs j ON h.job_id = j.id
        WHERE j.user_id = ? AND j.task_type = 'ai_process' AND (h.new_path LIKE ? OR h.new_path = ?)
        ORDER BY h.id DESC
    ''', (user_id, folder_pattern, os.path.abspath(folder_path)))
    
    history = c.fetchall()
    restored = 0
    
    for item in history:
        new_p = item['new_path']
        orig_p = item['original_path']
        
        if os.path.exists(new_p):
            try:
                parent = os.path.dirname(orig_p)
                if not os.path.exists(parent):
                    os.makedirs(parent, exist_ok=True)
                
                if os.path.exists(orig_p) and new_p != orig_p:
                    pass
                
                shutil.move(new_p, orig_p)
                restored += 1
                
                c.execute('DELETE FROM sort_history WHERE id = ?', (item['id'],))
            except Exception as e:
                print(f"Error restoring {new_p}: {e}")
                
    conn.commit()
    conn.close()
    return restored
