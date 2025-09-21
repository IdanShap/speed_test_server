#!/usr/bin/env python3

import argparse
import csv
import os
import sys
import time
import math
from urllib.parse import urlparse

try:
    import requests
except ImportError:
    print("This tool needs 'requests' (pip install requests)", file=sys.stderr)
    sys.exit(1)

def human_bps(bps):
    if bps is None: 
        return ""
    
    units = ["bps", "Kbps", "Mbps", "Gbps", "Tbps"]
    i = 0
    while bps >= 1000 and i < len(units) - 1:
        bps /= 1000.0
        i += 1
    return f"{bps:.2f} {units[i]}"
def write_row(writer, t0, now, bytes_total, bytes_during_itv, itv):
    elapsed = now - t0
    inst_bps = (bytes_during_itv * 8) / itv if itv > 0 else 0.0
    avg_bps = (bytes_total * 8) / elapsed if elapsed > 0 else 0.0
    writer.writerow({
        "ts_epoch_ms": int(now * 1000),
        "elapsed_s": f"{elapsed:.3f}",
        "bytes_total": bytes_total,
        "mbps_inst": f"{inst_bps/1e6:.3f}",
        "mbps_avg": f"{avg_bps/1e6:.3f}"
    })
def stream_download(url, interval, out_csv, timeout=30):
    r = requests.get(url, stream=True, timeout=timeout)
    r.raise_for_status()
    CHUNK = 256 * 1024  # 256KB
    t0 = last_t = time.time()
    bytes_total = 0
    bytes_window = 0
    
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ts_epoch_ms", "elapsed_s", "bytes_total", "mbps_inst", "mbps_avg"])
        w.writeheader()
        
        for chunk in r.iter_content(chunk_size=CHUNK):
            if not chunk: 
                continue
            
            bytes_total += len(chunk)
            bytes_window += len(chunk)
            now = time.time()
            
            if now - last_t >= interval:
                write_row(w, t0, now, bytes_total, bytes_window, now - last_t)
                bytes_window = 0
                last_t = now        
        # Final row (if there's a remaining partial window)
        now = time.time()
        if bytes_window > 0:
            write_row(w, t0, now, bytes_total, bytes_window, max(1e-6, now - last_t))
def file_reader(path, report_cb, interval, chunk_size=256*1024):
    """
    Returns a generator that feeds data for upload while simultaneously measuring speed.
    report_cb(total_bytes, window_bytes) will be called at each interval.
    """
    f = open(path, "rb")
    t0 = last_t = time.time()
    total = 0
    window = 0
    
    while True:
        data = f.read(chunk_size)
        if not data:
            # Final flush if there's remaining data
            now = time.time()
            if window > 0:
                report_cb(t0, last_t, now, total, window)
            break
        
        total += len(data)
        window += len(data)
        now = time.time()
        
        if now - last_t >= interval:
            report_cb(t0, last_t, now, total, window)
            window = 0
            last_t = now
        
        yield data
    
    f.close()
def stream_upload_put(file_path, put_url, interval, out_csv, timeout=30):
    # Uploads the file via HTTP PUT (target server must support PUT; e.g., transfer.sh supports upload with curl --upload-file).
    # We use a generator to control sampling during upload.
    rows = []
    
    def report_cb(t0, start_t, end_t, total, window):
        elapsed = end_t - t0
        inst_bps = (window * 8) / (end_t - start_t) if (end_t - start_t) > 0 else 0.0
        avg_bps = (total * 8) / elapsed if elapsed > 0 else 0.0
        rows.append({
            "ts_epoch_ms": int(end_t * 1000),
            "elapsed_s": f"{elapsed:.3f}",
            "bytes_total": total,
            "mbps_inst": f"{inst_bps/1e6:.3f}",
            "mbps_avg": f"{avg_bps/1e6:.3f}"
        })
    
    try:
        gen = file_reader(file_path, report_cb, interval)
        # File size - helps some servers
        size = os.path.getsize(file_path)
        
        # Important: Some web servers may limit upload size/duration. If the server blocks - try a different target. (e.g., transfer.sh, or signed S3/R2 URL)
        with requests.put(put_url, data=gen, headers={"Content-Length": str(size)}, timeout=timeout) as resp:
            resp.raise_for_status()
            print(f"Upload successful! Response: {resp.text[:100]}...")
    except requests.exceptions.ConnectTimeout:
        print(f"Connection timeout to {put_url}. The service might be down or unreachable.")
        print("Try using a different upload service or check your internet connection.")
        raise
    except requests.exceptions.RequestException as e:
        print(f"Upload failed: {e}")
        print("Consider using the 'upload-post' command for services that don't support PUT.")
        raise
    
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ts_epoch_ms", "elapsed_s", "bytes_total", "mbps_inst", "mbps_avg"])
        w.writeheader()
        w.writerows(rows)
def stream_upload_post(file_path, post_url, interval, out_csv, timeout=30):
    """
    Alternative upload using POST multipart/form-data for services that don't support PUT
    """
    rows = []
    
    def report_cb(t0, start_t, end_t, total, window):
        elapsed = end_t - t0
        inst_bps = (window * 8) / (end_t - start_t) if (end_t - start_t) > 0 else 0.0
        avg_bps = (total * 8) / elapsed if elapsed > 0 else 0.0
        rows.append({
            "ts_epoch_ms": int(end_t * 1000),
            "elapsed_s": f"{elapsed:.3f}",
            "bytes_total": total,
            "mbps_inst": f"{inst_bps/1e6:.3f}",
            "mbps_avg": f"{avg_bps/1e6:.3f}"
        })
    
    # For POST uploads, we need to read the file first
    file_size = os.path.getsize(file_path)
    t0 = time.time()
    last_t = t0
    bytes_total = 0
    
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (os.path.basename(file_path), f, 'application/octet-stream')}
            
            # Custom adapter to track upload progress
            class ProgressAdapter(requests.adapters.HTTPAdapter):
                def __init__(self, callback, interval):
                    super().__init__()
                    self.callback = callback
                    self.interval = interval
                    self.last_report = time.time()
                    self.bytes_sent = 0
                
                def send(self, request, **kwargs):
                    # This is a simplified progress tracking
                    # In a real implementation, you'd need to wrap the data
                    return super().send(request, **kwargs)
            
            # Simple approach: just time the entire upload
            start_time = time.time()
            response = requests.post(post_url, files=files, timeout=timeout)
            end_time = time.time()
            
            response.raise_for_status()
            
            # Add a single measurement for the entire upload
            elapsed = end_time - start_time
            avg_bps = (file_size * 8) / elapsed if elapsed > 0 else 0.0
            rows.append({
                "ts_epoch_ms": int(end_time * 1000),
                "elapsed_s": f"{elapsed:.3f}",
                "bytes_total": file_size,
                "mbps_inst": f"{avg_bps/1e6:.3f}",
                "mbps_avg": f"{avg_bps/1e6:.3f}"
            })
            
    except Exception as e:
        print(f"Upload failed: {e}")
        raise
    
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ts_epoch_ms", "elapsed_s", "bytes_total", "mbps_inst", "mbps_avg"])
        w.writeheader()
        w.writerows(rows)
def main():
    p = argparse.ArgumentParser(description="Client-side file upload/download with 100ms-rate sampling")
    sub = p.add_subparsers(dest="cmd", required=True)
    
    pd = sub.add_parser("download", help="HTTP/HTTPS download sampling")
    pd.add_argument("--url", required=True)
    pd.add_argument("--interval", type=float, default=0.1, help="sampling interval seconds (e.g. 0.1)")
    pd.add_argument("--out_csv", default="download.csv")
    pd.add_argument("--timeout", type=int, default=60)
    
    pu = sub.add_parser("upload", help="HTTP PUT upload sampling")
    pu.add_argument("--file", required=True)
    pu.add_argument("--put-url", required=True, help="Destination PUT URL")
    pu.add_argument("--interval", type=float, default=0.1)
    pu.add_argument("--out_csv", default="upload.csv")
    pu.add_argument("--timeout", type=int, default=120)
    
    pp = sub.add_parser("upload-post", help="HTTP POST upload sampling (multipart/form-data)")
    pp.add_argument("--file", required=True)
    pp.add_argument("--post-url", required=True, help="Destination POST URL (e.g. https://file.io, https://0x0.st)")
    pp.add_argument("--interval", type=float, default=0.1)
    pp.add_argument("--out_csv", default="upload.csv")
    pp.add_argument("--timeout", type=int, default=120)
    
    args = p.parse_args()
    
    if args.cmd == "download":
        print(f"Downloading from {args.url} ...")
        stream_download(args.url, args.interval, args.out_csv, args.timeout)
        print(f"Wrote {args.out_csv}")
    elif args.cmd == "upload":
        if not os.path.exists(args.file):
            print(f"File not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        print(f"Uploading {args.file} to {args.put_url} using HTTP PUT...")
        try:
            stream_upload_put(args.file, args.put_url, args.interval, args.out_csv, args.timeout)
            print(f"Wrote {args.out_csv}")
        except Exception as e:
            print(f"Upload failed: {e}")
            print("\nTip: Try 'upload-post' command for better compatibility with upload services.")
            sys.exit(1)
    elif args.cmd == "upload-post":
        if not os.path.exists(args.file):
            print(f"File not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        print(f"Uploading {args.file} to {args.post_url} using HTTP POST...")
        try:
            stream_upload_post(args.file, args.post_url, args.interval, args.out_csv, args.timeout)
            print(f"Wrote {args.out_csv}")
        except Exception as e:
            print(f"Upload failed: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()