#!/usr/bin/env python3
"""
Setup script to create test files for the speed test server
"""

import os
import random

def create_test_file(filename, size_mb):
    """Create a test file with random data"""
    print(f"Creating {filename} ({size_mb} MB)...")
    
    with open(filename, 'wb') as f:
        chunk_size = 1024 * 1024  # 1MB chunks
        for i in range(size_mb):
            # Create semi-random data (faster than truly random)
            chunk = bytes([random.randint(0, 255) for _ in range(min(chunk_size, 1024))]) * (chunk_size // 1024)
            if chunk_size % 1024:
                chunk += bytes([random.randint(0, 255) for _ in range(chunk_size % 1024)])
            f.write(chunk)
    
    print(f"Created {filename}")

def main():
    # Create downloads directory
    downloads_dir = "downloads"
    os.makedirs(downloads_dir, exist_ok=True)
    
    # Create test files of various sizes
    test_files = [
        ("test_1mb.bin", 1),
        ("test_10mb.bin", 10),
        ("test_100mb.bin", 100),
        ("test_500mb.bin", 500),
        ("test_1000mb.bin", 1000),
        ("test_10000mb.bin", 10000),
    ]
    
    for filename, size_mb in test_files:
        filepath = os.path.join(downloads_dir, filename)
        if not os.path.exists(filepath):
            create_test_file(filepath, size_mb)
        else:
            print(f"{filepath} already exists, skipping...")
    
    print("\nTest files created successfully!")
    print("You can now start the server and test downloads with these files.")
    print(f"Files are located in: {os.path.abspath(downloads_dir)}")

if __name__ == "__main__":
    main()