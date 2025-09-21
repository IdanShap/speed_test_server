#!/usr/bin/env python3

import os
import tempfile
import time
from flask import Flask, request, send_file, jsonify, make_response
from werkzeug.utils import secure_filename
import argparse

app = Flask(__name__)

# Configuration
UPLOAD_FOLDER = 'uploads'
DOWNLOAD_FOLDER = 'downloads'
MAX_CONTENT_LENGTH = 16 * 1024 * 1024 * 1024  # 16GB max file size

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['DOWNLOAD_FOLDER'] = DOWNLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

@app.route('/')
def index():
    """Basic info page"""
    return """
    <h1>Speed Test Server</h1>
    <h2>Available Endpoints:</h2>
    <ul>
        <li><strong>GET /download/&lt;filename&gt;</strong> - Download a file</li>
        <li><strong>GET /download/test/&lt;size_mb&gt;</strong> - Download test data of specified size in MB</li>
        <li><strong>PUT /upload/&lt;filename&gt;</strong> - Upload a file via PUT</li>
        <li><strong>POST /upload</strong> - Upload a file via POST (multipart/form-data)</li>
        <li><strong>GET /files</strong> - List available files for download</li>
    </ul>
    <p>Use with the speed test client script for measuring upload/download speeds.</p>
    """

@app.route('/download/<filename>')
def download_file(filename):
    """Download a specific file"""
    try:
        filepath = os.path.join(app.config['DOWNLOAD_FOLDER'], secure_filename(filename))
        if not os.path.exists(filepath):
            return jsonify({'error': f'File {filename} not found'}), 404
        
        return send_file(filepath, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download/test/<int:size_mb>')
def download_test_data(size_mb):
    """Generate and stream test data of specified size in MB"""
    try:
        if size_mb <= 0 or size_mb > 10240:  # Max 10GB
            return jsonify({'error': 'Size must be between 1 and 10240 MB'}), 400
        
        def generate_data():
            chunk_size = 1024 * 1024  # 1MB chunks
            pattern = b'A' * chunk_size
            
            for i in range(size_mb):
                yield pattern
        
        response = make_response(generate_data())
        response.headers['Content-Type'] = 'application/octet-stream'
        response.headers['Content-Disposition'] = f'attachment; filename=test_data_{size_mb}mb.bin'
        response.headers['Content-Length'] = str(size_mb * 1024 * 1024)
        
        return response
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload/<filename>', methods=['PUT'])
def upload_file_put(filename):
    """Handle file upload via PUT method"""
    try:
        filename = secure_filename(filename)
        if not filename:
            return jsonify({'error': 'Invalid filename'}), 400
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Get content length
        content_length = request.content_length
        if content_length is None:
            return jsonify({'error': 'Content-Length header required'}), 400
        
        # Stream the upload directly to file
        with open(filepath, 'wb') as f:
            bytes_written = 0
            chunk_size = 64 * 1024  # 64KB chunks
            
            while bytes_written < content_length:
                chunk = request.stream.read(min(chunk_size, content_length - bytes_written))
                if not chunk:
                    break
                f.write(chunk)
                bytes_written += len(chunk)
        
        file_size = os.path.getsize(filepath)
        
        return jsonify({
            'message': f'File {filename} uploaded successfully via PUT',
            'filename': filename,
            'size_bytes': file_size,
            'size_mb': round(file_size / (1024 * 1024), 2)
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload', methods=['POST'])
def upload_file_post():
    """Handle file upload via POST method (multipart/form-data)"""
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({'error': 'No file part in request'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file:
            filename = secure_filename(file.filename)
            if not filename:
                # Generate a filename if none provided
                timestamp = int(time.time())
                filename = f'upload_{timestamp}.bin'
            
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            file_size = os.path.getsize(filepath)
            
            return jsonify({
                'message': f'File {filename} uploaded successfully via POST',
                'filename': filename,
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2)
            }), 200
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/files', methods=['GET'])
def list_files():
    """List available files for download"""
    try:
        download_files = []
        if os.path.exists(app.config['DOWNLOAD_FOLDER']):
            for filename in os.listdir(app.config['DOWNLOAD_FOLDER']):
                filepath = os.path.join(app.config['DOWNLOAD_FOLDER'], filename)
                if os.path.isfile(filepath):
                    size = os.path.getsize(filepath)
                    download_files.append({
                        'filename': filename,
                        'size_bytes': size,
                        'size_mb': round(size / (1024 * 1024), 2)
                    })
        
        upload_files = []
        if os.path.exists(app.config['UPLOAD_FOLDER']):
            for filename in os.listdir(app.config['UPLOAD_FOLDER']):
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                if os.path.isfile(filepath):
                    size = os.path.getsize(filepath)
                    upload_files.append({
                        'filename': filename,
                        'size_bytes': size,
                        'size_mb': round(size / (1024 * 1024), 2)
                    })
        
        return jsonify({
            'download_files': download_files,
            'uploaded_files': upload_files
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': time.time(),
        'upload_folder': app.config['UPLOAD_FOLDER'],
        'download_folder': app.config['DOWNLOAD_FOLDER']
    })

def main():
    parser = argparse.ArgumentParser(description='Speed Test Server')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=8080, help='Port to bind to (default: 8080)')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--upload-folder', default='uploads', help='Upload folder path')
    parser.add_argument('--download-folder', default='downloads', help='Download folder path')
    
    args = parser.parse_args()
    
    # Update configuration
    app.config['UPLOAD_FOLDER'] = args.upload_folder
    app.config['DOWNLOAD_FOLDER'] = args.download_folder
    
    # Ensure directories exist
    os.makedirs(args.upload_folder, exist_ok=True)
    os.makedirs(args.download_folder, exist_ok=True)
    
    print(f"Starting Speed Test Server on {args.host}:{args.port}")
    print(f"Upload folder: {os.path.abspath(args.upload_folder)}")
    print(f"Download folder: {os.path.abspath(args.download_folder)}")
    print(f"Access the server at: http://{args.host}:{args.port}")
    
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)

if __name__ == '__main__':
    main()