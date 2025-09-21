# Speed Test Server

A simple web server designed to work with the speed test client script for measuring upload and download speeds.

## Features

- **Download Testing**: Serve files for download speed testing
- **Upload Testing**: Accept file uploads via PUT and POST methods
- **Dynamic Test Data**: Generate test data of any size on-the-fly
- **File Management**: List uploaded and available files

## Installation

1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

2. (Optional) Create test files for download testing:
```bash
python create_test_files.py
```

## Usage

### Starting the Server

```bash
# Basic usage (default: host=0.0.0.0, port=8080)
python speed_test_server.py

# Custom host and port
python speed_test_server.py --host 127.0.0.1 --port 5000

# With debug mode
python speed_test_server.py --debug

# Custom upload/download folders
python speed_test_server.py --upload-folder /path/to/uploads --download-folder /path/to/downloads
```

### Available Endpoints

- **GET /** - Server information page
- **GET /download/\<filename\>** - Download a specific file
- **GET /download/test/\<size_mb\>** - Download dynamically generated test data
- **PUT /upload/\<filename\>** - Upload a file via PUT method
- **POST /upload** - Upload a file via POST (multipart/form-data)
- **GET /files** - List available files
- **GET /health** - Health check endpoint

## Testing with the Speed Test Client

### Download Speed Test

```bash
# Download a specific file
python speed_test_client.py download --url http://localhost:8080/download/test_100mb.bin

# Download dynamically generated test data (e.g., 500MB)
python speed_test_client.py download --url http://localhost:8080/download/test/500

# Custom sampling interval and output file
python speed_test_client.py download --url http://localhost:8080/download/test/100 --interval 0.05 --out_csv my_download_test.csv
```

### Upload Speed Test

```bash
# Upload via PUT method
python speed_test_client.py upload --file /path/to/test/file.bin --put-url http://localhost:8080/upload/uploaded_file.bin

# Upload via POST method (more compatible)
python speed_test_client.py upload-post --file /path/to/test/file.bin --post-url http://localhost:8080/upload

# Custom sampling and timeout
python speed_test_client.py upload --file test.bin --put-url http://localhost:8080/upload/test.bin --interval 0.1 --timeout 300
```

## Server Configuration

### Environment Variables

You can configure the server using command-line arguments:

- `--host`: Host to bind to (default: 0.0.0.0)
- `--port`: Port to bind to (default: 8080)
- `--upload-folder`: Directory for uploaded files (default: uploads)
- `--download-folder`: Directory for downloadable files (default: downloads)
- `--debug`: Enable Flask debug mode

### File Size Limits

- Maximum upload size: 16GB (configurable in code)
- Maximum test data generation: 10GB per request

## Directory Structure

```
.
├── speed_test_server.py      # Main server script
├── speed_test_client.py            # Speed test client
├── requirements.txt          # Python dependencies
├── create_test_files.py      # Test file creation utility
├── README.md                # This file
├── uploads/                 # Uploaded files (created automatically)
└── downloads/               # Files available for download
    ├── test_1mb.bin
    ├── test_10mb.bin
    ├── test_100mb.bin
    └── test_500mb.bin
```

## Example Workflow

1. **Start the server:**
```bash
python speed_test_server.py
```

2. **Create test files (optional):**
```bash
python create_test_files.py
```

3. **Test download speed:**
```bash
python speed_test_client.py download --url http://localhost:8080/download/test/100
```

4. **Test upload speed:**
```bash
python speed_test_client.py upload-post --file downloads/test_10mb.bin --post-url http://localhost:8080/upload
```

5. **View results:**
   - Download results: `download.csv`
   - Upload results: `upload.csv`

## Notes

- The server creates `uploads/` and `downloads/` directories automatically
- All uploaded files are stored in the uploads directory
- The `/download/test/<size_mb>` endpoint generates data on-the-fly, so no disk space is used
- For production use, consider adding authentication and rate limiting
- The server supports both IPv4 and IPv6 when binding to 0.0.0.0

## Troubleshooting

- **Connection refused**: Make sure the server is running and the port is correct
- **File not found**: Check that files exist in the downloads directory or use `/files` endpoint to list available files
- **Upload fails**: Try using the POST method instead of PUT if the PUT method doesn't work
- **Large file uploads**: Increase the timeout value for large files