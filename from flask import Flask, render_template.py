from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify
import pandas as pd
import os
import io
import re
import plotly.express as px
import json

app = Flask(__name__)
app.secret_key = 'super_secret_key'
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# User credentials (in memory for demo)
USERS = {"admin": "admin"}

def get_stats(df, dupes_del=0):
    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing": int(df.isnull().sum().sum()),
        "duplicates": int(df.duplicated().sum()),
        "duplicates_deleted": dupes_del,
        "dtypes": df.dtypes.astype(str).to_dict()
    }

def get_visualization(df):
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    vis_data = {}
    
    plot_col = None
    if cat_cols:
        plot_col = cat_cols[0]
    elif numeric_cols:
        plot_col = numeric_cols[0]
        
    if plot_col:
        counts = df[plot_col].value_counts().reset_index()
        counts.columns = [plot_col, 'count']
        counts = counts.head(15) 
        if not counts.empty:
            fig = px.bar(counts, x=plot_col, y='count', template="plotly_dark", color_discrete_sequence=['#00f0ff'])
            fig.update_layout(
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#8b949e'),
                margin=dict(l=20, r=20, t=40, b=20),
                xaxis_title=plot_col,
                yaxis_title='Count'
            )
            vis_data['chart1'] = json.loads(fig.to_json())
            
    return vis_data

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username')
        password = request.form.get('password')
        
        if action == 'login':
            if username in USERS and USERS[username] == password:
                session['logged_in'] = True
                session['username'] = username
                return redirect(url_for('dashboard'))
            else:
                return render_template('login.html', error="Invalid credentials")
        elif action == 'signup':
            if username in USERS:
                return render_template('login.html', error="Username already exists. Please login.", is_signup=True)
            else:
                USERS[username] = password
                session['logged_in'] = True
                session['username'] = username
                return redirect(url_for('dashboard'))
    
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
        
    return render_template('login.html', is_signup=False)

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    session.pop('filename', None)
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET'])
def dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    return render_template('dashboard.html', username=session.get('username'))

@app.route('/upload', methods=['POST'])
def upload():
    if not session.get('logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    filename = str(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'current_data.csv' if filename.endswith('.csv') else 'current_data.xlsx')
    file.save(filepath)
    
    session['filename'] = filepath
    session['original_filename'] = filename
    
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(filepath)
        else:
            df = pd.read_excel(filepath)
            
        session['dupes_deleted'] = 0
            
        stats = get_stats(df, session['dupes_deleted'])
        vis = get_visualization(df)
        columns = df.columns.tolist()
        
        # Save both raw and working copy
        df.to_parquet(os.path.join(app.config['UPLOAD_FOLDER'], 'raw.parquet'))
        df.to_parquet(os.path.join(app.config['UPLOAD_FOLDER'], 'working.parquet'))
        
        return jsonify({"success": True, "stats": stats, "visualizations": vis, "columns": columns, "filename": filename, "data": df.head(10).to_html(classes="data-table", index=False)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/clean', methods=['POST'])
def clean():
    if not session.get('logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    action = request.json.get('action')
    target_col = request.json.get('column')
    
    working_path = os.path.join(app.config['UPLOAD_FOLDER'], 'working.parquet')
    if not os.path.exists(working_path):
        return jsonify({"error": "No data source available"}), 400
        
    df = pd.read_parquet(working_path)
    message = "Data cleaned successfully"
    
    try:
        if action == 'remove_duplicates':
            before = len(df)
            df = df.drop_duplicates()
            after = len(df)
            session['dupes_deleted'] = session.get('dupes_deleted', 0) + (before - after)
            message = f"Removed {before - after} duplicate rows."
            
        elif action == 'remove_empty':
            before = len(df)
            df = df.dropna(how='all')
            after = len(df)
            message = f"Removed {before - after} empty rows."
            
        elif action == 'fill_missing':
            # Basic fill
            for col in df.columns:
                if pd.api.types.is_numeric_dtype(df[col]):
                    df[col] = df[col].fillna(df[col].mean())
                else:
                    df[col] = df[col].fillna("Unknown")
            message = "Filled missing values."
            
        elif action == 'upper':
            if target_col and target_col in df.columns:
                df[target_col] = df[target_col].astype(str).str.upper()
                message = f"Converted {target_col} to uppercase."
                
        elif action == 'lower':
            if target_col and target_col in df.columns:
                df[target_col] = df[target_col].astype(str).str.lower()
                message = f"Converted {target_col} to lowercase."
                
        elif action == 'remove_special':
            if target_col and target_col in df.columns:
                df[target_col] = df[target_col].astype(str).apply(lambda x: re.sub(r'[^a-zA-Z0-9\s]', '', x))
                message = f"Removed special characters from {target_col}."
                
        df.to_parquet(working_path)
        stats = get_stats(df, session.get('dupes_deleted', 0))
        vis = get_visualization(df)
        
        return jsonify({"success": True, "message": message, "stats": stats, "visualizations": vis, "data": df.head(10).to_html(classes="data-table", index=False)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/data_state', methods=['GET'])
def data_state():
    if not session.get('logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    view_type = request.args.get('view', 'after')
    file_name = 'raw.parquet' if view_type == 'before' else 'working.parquet'
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], file_name)
    
    if not os.path.exists(file_path):
        return jsonify({"error": "Data not found"}), 404
        
    try:
        df = pd.read_parquet(file_path)
        
        dupes_del = session.get('dupes_deleted', 0) if view_type == 'after' else 0
        stats = get_stats(df, dupes_del)
        vis = get_visualization(df)
        return jsonify({"success": True, "stats": stats, "visualizations": vis, "data": df.head(10).to_html(classes="data-table", index=False)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/download/<format>')
def download(format):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    working_path = os.path.join(app.config['UPLOAD_FOLDER'], 'working.parquet')
    if not os.path.exists(working_path):
        return "No data to download", 400
        
    df = pd.read_parquet(working_path)
    
    if format == 'csv':
        buffer = io.BytesIO()
        df.to_csv(buffer, index=False)
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name='cleaned_data.csv', mimetype='text/csv')
    elif format == 'excel':
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            df.to_excel(writer, index=False)
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name='cleaned_data.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    
    return "Invalid format", 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)
