from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from utils.db import init_db, get_db_connection
from utils.sorter import sort_files, desort_files, desort_folder, remove_empty_folders, restore_folder_names, is_folder_sorted
from utils.duplicates import remove_duplicates, restore_duplicates, restore_folder_duplicates
from utils.ai_module import ai_process_files, restore_ai_names
import os
import json
import webbrowser
import sys
from threading import Timer

app = Flask(__name__)
app.secret_key = 'ai-powered-file-sorter-secret'

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Update template and static folders for EXE compatibility
app.template_folder = resource_path('templates')
app.static_folder = resource_path('static')

def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000/")

# Initialize DB
init_db()

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user:
            if check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                return redirect(url_for('dashboard'))
            else:
                flash('Incorrect Password', 'danger')
        else:
            flash('Email not found. Please register.', 'warning')
            
    return render_template('login.html', is_login=True)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if user:
            flash('Email already registered', 'warning')
            conn.close()
        else:
            conn.execute('INSERT INTO users (email, password) VALUES (?, ?)', 
                         (email, generate_password_hash(password)))
            conn.commit()
            conn.close()
            flash('Registration successful. Please login.', 'success')
            return redirect(url_for('login'))
            
    return render_template('register.html', is_login=False)

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    from datetime import datetime

    def time_ago(ts):
        try:
            dt = datetime.strptime(ts, '%Y-%m-%d %H:%M:%S')
            diff = int((datetime.utcnow() - dt).total_seconds())
            if diff < 60: return f"{diff}s ago"
            elif diff < 3600: return f"{diff//60}m ago"
            elif diff < 86400: return f"{diff//3600}h ago"
            else: return f"{diff//86400}d ago"
        except: return "recently"

    conn = get_db_connection()
    jobs = conn.execute('SELECT * FROM jobs WHERE user_id = ? ORDER BY timestamp DESC', (session['user_id'],)).fetchall()

    total_sorted = 0
    total_dupes_removed = 0
    total_time = 0.0
    categories_agg = {}
    recent_activity = []

    for job in jobs:
        total_time += job['time_taken']
        details = json.loads(job['details']) if job['details'] else {}
        ago = time_ago(job['timestamp'])
        if job['task_type'] == 'sort':
            total_sorted += job['files_processed']
            for k, v in details.items():
                categories_agg[k] = categories_agg.get(k, 0) + v
            recent_activity.append({'id': job['id'], 'text': f"Sorted {job['files_processed']} files", 'type': 'sort', 'ago': ago})
        elif job['task_type'] == 'deduplicate':
            total_dupes_removed += details.get('removed', 0)
            recent_activity.append({'id': job['id'], 'text': f"Removed {details.get('removed', 0)} duplicates", 'type': 'deduplicate', 'deleted': details.get('deleted_files', []), 'ago': ago})
        elif job['task_type'] == 'ai_process':
            recent_activity.append({'id': job['id'], 'text': f"AI Processed {job['files_processed']} files", 'type': 'ai_process', 'ago': ago})

    # Recent folders from sort history
    recent_folders = []
    folder_rows = conn.execute(
        'SELECT DISTINCT original_path FROM sort_history WHERE user_id = ? ORDER BY id DESC LIMIT 50',
        (session['user_id'],)
    ).fetchall()
    seen = set()
    for row in folder_rows:
        folder = os.path.dirname(row['original_path'])
        if folder not in seen:
            seen.add(folder)
            recent_folders.append(folder)
        if len(recent_folders) >= 5:
            break

    # Storage saved from duplicate backups
    storage_saved_bytes = 0
    backup_rows = conn.execute(
        'SELECT backup_path FROM dedupe_history WHERE user_id = ?', (session['user_id'],)
    ).fetchall()
    for row in backup_rows:
        bp = row['backup_path']
        if bp and os.path.exists(bp):
            try: storage_saved_bytes += os.path.getsize(bp)
            except: pass

    if storage_saved_bytes > 1024**3:
        storage_saved_str = f"{storage_saved_bytes/1024**3:.1f} GB"
    elif storage_saved_bytes > 1024**2:
        storage_saved_str = f"{storage_saved_bytes/1024**2:.1f} MB"
    elif storage_saved_bytes > 1024:
        storage_saved_str = f"{storage_saved_bytes/1024:.1f} KB"
    else:
        storage_saved_str = f"{storage_saved_bytes} B"

    # Total jobs
    total_jobs = conn.execute('SELECT COUNT(*) FROM jobs WHERE user_id = ?', (session['user_id'],)).fetchone()[0]

    # Top category
    top_category = max(categories_agg, key=categories_agg.get) if categories_agg else None

    conn.close()

    # AI / Tesseract status
    try:
        from utils.ai_module import find_tesseract
        import pytesseract as _pt
        _pt.pytesseract.tesseract_cmd = find_tesseract()
        tess_v = str(_pt.get_tesseract_version())
        ai_status = {'available': True, 'version': f'v{tess_v}'}
    except:
        ai_status = {'available': False, 'version': 'Not Found'}

    stats = {
        'total_sorted': total_sorted,
        'total_dupes': total_dupes_removed,
        'categories': categories_agg,
        'total_time': round(total_time, 2),
        'recent_activity': recent_activity[:5],
        'recent_folders': recent_folders,
        'storage_saved': storage_saved_str,
        'total_jobs': total_jobs,
        'ai_status': ai_status,
        'top_category': top_category,
    }
    return render_template('dashboard.html', stats=stats)


@app.route('/sorter', methods=['GET'])
def sorter():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('sorter.html')

@app.route('/sort', methods=['POST'])
def handle_sort():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        res = sort_files(folder_path, session['user_id'])
        return jsonify(res)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/check_sorted', methods=['POST'])
def handle_check_sorted():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        is_sorted = is_folder_sorted(folder_path)
        return jsonify({'is_sorted': is_sorted})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/remove_duplicates', methods=['POST'])
def handle_remove_duplicates():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    mode = data.get('mode', 'temporary') # Default to temporary
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        res = remove_duplicates(folder_path, session['user_id'], mode)
        return jsonify(res)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/ai_process', methods=['POST'])
def handle_ai_process():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        res = ai_process_files(folder_path, session['user_id'])
        return jsonify(res)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/check_ai_renamed', methods=['POST'])
def handle_check_ai_renamed():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    conn = get_db_connection()
    c = conn.cursor()
    folder_pattern = os.path.abspath(folder_path) + os.sep + '%'
    c.execute('''
        SELECT count(*) FROM sort_history h
        JOIN jobs j ON h.job_id = j.id
        WHERE j.user_id = ? AND j.task_type = 'ai_process' AND (h.new_path LIKE ? OR h.new_path = ?)
    ''', (session['user_id'], folder_pattern, os.path.abspath(folder_path)))
    count = c.fetchone()[0]
    conn.close()
    
    return jsonify({'already_named': count > 0})

@app.route('/undo_ai_rename', methods=['POST'])
def handle_undo_ai_rename():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        restored = restore_ai_names(folder_path, session['user_id'])
        return jsonify({'restored': restored, 'message': f'Successfully restored {restored} AI-renamed files to original names.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/desort', methods=['POST'])
def handle_desort():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    job_id = data.get('job_id')
    folder_path = data.get('folder_path')
    
    if folder_path:
        try:
            # First, restore original filenames from history
            names_restored = restore_folder_names(folder_path, session['user_id'])
            # Then, flatten folders
            folders_flattened = desort_folder(folder_path)
            
            total = names_restored + folders_flattened
            return jsonify({'restored': total, 'message': f'Successfully restored {names_restored} filenames and cleaned up the directory.'})
        except Exception as e:
            return jsonify({'error': str(e)}), 400

    if not job_id:
        # If no specific job_id, undo the last sort
        conn = get_db_connection()
        last_job = conn.execute('SELECT id FROM jobs WHERE user_id = ? AND task_type IN ("sort", "ai_process") ORDER BY timestamp DESC LIMIT 1', (session['user_id'],)).fetchone()
        conn.close()
        if not last_job:
            return jsonify({'error': 'No previous sort found'}), 400
        job_id = last_job['id']

    try:
        restored = desort_files(job_id, session['user_id'])
        return jsonify({'restored': restored, 'message': f'{restored} files restored to original locations.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/remove_empty_folders', methods=['POST'])
def handle_remove_empty_folders():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    folder_path = data.get('folder_path')
    if not folder_path:
        return jsonify({'error': 'No path provided'}), 400
        
    try:
        removed = remove_empty_folders(folder_path)
        return jsonify({'message': f'Successfully removed {removed} empty folders.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/results', methods=['GET'])
def results():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    job_id = request.args.get('job_id')
    conn = get_db_connection()
    if job_id:
        job = conn.execute('SELECT * FROM jobs WHERE id = ? AND user_id = ?', (job_id, session['user_id'])).fetchone()
    else:
        job = conn.execute('SELECT * FROM jobs WHERE user_id = ? ORDER BY timestamp DESC LIMIT 1', (session['user_id'],)).fetchone()
    conn.close()
    
    if not job:
        flash("No active job results to display.", "info")
        return redirect(url_for('dashboard'))
        
    details = json.loads(job['details']) if job['details'] else {}
    return render_template('results.html', job=job, details=details)

@app.route('/restore_duplicates', methods=['POST'])
def handle_restore_duplicates():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    job_id = data.get('job_id')
    folder_path = data.get('folder_path')
    
    if not job_id and not folder_path:
        return jsonify({'error': 'No job ID or folder path provided'}), 400
        
    try:
        if job_id:
            restored = restore_duplicates(job_id, session['user_id'])
        else:
            restored = restore_folder_duplicates(folder_path, session['user_id'])
            
        return jsonify({'restored': restored, 'message': f'{restored} duplicates restored to original locations.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/clear_history', methods=['POST'])
def clear_history():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM jobs WHERE user_id = ?', (session['user_id'],))
    conn.commit()
    conn.close()
    
    flash('History cleared successfully.', 'success')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    # Automatically open the browser after a 1.5 second delay
    Timer(1.5, open_browser).start()
    app.run(debug=False, host='127.0.0.1', port=5000)
