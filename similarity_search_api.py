from flask import Flask, request, jsonify
import pandas as pd
from fuzzywuzzy import fuzz
from fuzzywuzzy import process
import os
import tempfile
import json

app = Flask(__name__)

# Store uploaded files temporarily
uploaded_files = {}

def load_file(file_path):
    """Load a CSV file into a DataFrame."""
    try:
        df = pd.read_csv(file_path, encoding='utf-8')
        return df
    except UnicodeDecodeError:
        try:
            df = pd.read_csv(file_path, encoding='latin-1')
            return df
        except Exception as e:
            return None, f"Encoding error: {str(e)}"
    except FileNotFoundError:
        return None, "File not found"
    except Exception as e:
        return None, f"Error loading file: {str(e)}"

def compare_similarity(df1, col1, df2, col2, threshold=80):
    """
    Compare two columns from different DataFrames using fuzzy matching.
    Returns matches with similarity scores.
    """
    results = []

    # Create a list of values for matching
    df2_col_str = df2[col2].dropna().astype(str)

    for idx1, val1 in enumerate(df1[col1]):
        # Skip NaN values
        if pd.isna(val1):
            continue

        # Find best match in df2
        matches = process.extractBests(str(val1),
                                      df2_col_str.values,
                                      scorer=fuzz.token_set_ratio,
                                      score_cutoff=threshold)

        for match_val, score in matches:
            # Find the index in the original dataframe
            match_indices = df2[df2[col2].astype(str) == match_val].index.tolist()
            if match_indices:
                match_idx = match_indices[0]
                results.append({
                    'file1_row': idx1,
                    f'file1_{col1}': str(val1),
                    'file2_row': match_idx,
                    f'file2_{col2}': str(match_val),
                    'similarity_score': score
                })

    return results

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "message": "Similarity Search API is running"})

@app.route('/upload', methods=['POST'])
def upload_file():
    """Upload a CSV file"""
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400

    if not file.filename.endswith('.csv'):
        return jsonify({"error": "Only CSV files are supported"}), 400

    try:
        # Save file temporarily
        temp_dir = tempfile.mkdtemp()
        file_path = os.path.join(temp_dir, file.filename)
        file.save(file_path)

        # Load and validate file
        df, error = load_file(file_path)
        if df is None:
            os.remove(file_path)
            os.rmdir(temp_dir)
            return jsonify({"error": error}), 400

        # Store file info
        file_id = str(len(uploaded_files) + 1)
        uploaded_files[file_id] = {
            'path': file_path,
            'name': file.filename,
            'dataframe': df,
            'columns': list(df.columns)
        }

        return jsonify({
            "file_id": file_id,
            "filename": file.filename,
            "columns": list(df.columns),
            "row_count": len(df),
            "message": "File uploaded successfully"
        })

    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500

@app.route('/files', methods=['GET'])
def list_files():
    """List uploaded files"""
    files_info = []
    for file_id, file_info in uploaded_files.items():
        files_info.append({
            "file_id": file_id,
            "filename": file_info['name'],
            "columns": file_info['columns'],
            "row_count": len(file_info['dataframe'])
        })

    return jsonify({"files": files_info})

@app.route('/compare', methods=['POST'])
def compare_files():
    """Compare two uploaded files"""
    data = request.get_json()

    if not data:
        return jsonify({"error": "No JSON data provided"}), 400

    required_fields = ['file1_id', 'file2_id', 'column1', 'column2', 'threshold']
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"Missing required field: {field}"}), 400

    file1_id = data['file1_id']
    file2_id = data['file2_id']
    column1 = data['column1']
    column2 = data['column2']
    threshold = data['threshold']

    # Validate threshold
    if not isinstance(threshold, (int, float)) or not (0 <= threshold <= 100):
        return jsonify({"error": "Threshold must be a number between 0 and 100"}), 400

    # Check if files exist
    if file1_id not in uploaded_files:
        return jsonify({"error": f"File 1 with ID {file1_id} not found"}), 404
    if file2_id not in uploaded_files:
        return jsonify({"error": f"File 2 with ID {file2_id} not found"}), 404

    df1 = uploaded_files[file1_id]['dataframe']
    df2 = uploaded_files[file2_id]['dataframe']

    # Check if columns exist
    if column1 not in df1.columns:
        return jsonify({"error": f"Column '{column1}' not found in file 1"}), 400
    if column2 not in df2.columns:
        return jsonify({"error": f"Column '{column2}' not found in file 2"}), 400

    try:
        # Perform comparison
        results = compare_similarity(df1, column1, df2, column2, threshold)

        return jsonify({
            "file1": uploaded_files[file1_id]['name'],
            "file2": uploaded_files[file2_id]['name'],
            "column1": column1,
            "column2": column2,
            "threshold": threshold,
            "matches_found": len(results),
            "results": results
        })

    except Exception as e:
        return jsonify({"error": f"Comparison failed: {str(e)}"}), 500

@app.route('/files/<file_id>', methods=['DELETE'])
def delete_file(file_id):
    """Delete an uploaded file"""
    if file_id not in uploaded_files:
        return jsonify({"error": "File not found"}), 404

    try:
        file_info = uploaded_files[file_id]
        os.remove(file_info['path'])
        os.rmdir(os.path.dirname(file_info['path']))
        del uploaded_files[file_id]

        return jsonify({"message": "File deleted successfully"})

    except Exception as e:
        return jsonify({"error": f"Delete failed: {str(e)}"}), 500

@app.route('/clear', methods=['POST'])
def clear_all():
    """Clear all uploaded files"""
    try:
        for file_info in uploaded_files.values():
            try:
                os.remove(file_info['path'])
                os.rmdir(os.path.dirname(file_info['path']))
            except:
                pass  # Ignore cleanup errors

        uploaded_files.clear()
        return jsonify({"message": "All files cleared"})

    except Exception as e:
        return jsonify({"error": f"Clear failed: {str(e)}"}), 500

if __name__ == '__main__':
    print("=== Similarity Search Flask API ===")
    print("Starting server on http://localhost:5000")
    print("\nAvailable endpoints:")
    print("GET  /health          - Health check")
    print("POST /upload          - Upload CSV file")
    print("GET  /files           - List uploaded files")
    print("POST /compare         - Compare two files")
    print("DELETE /files/<id>    - Delete a file")
    print("POST /clear           - Clear all files")
    print("\nUse tools like curl, Postman, or a web browser to interact with the API.")

    app.run(debug=True, host='0.0.0.0', port=5000)