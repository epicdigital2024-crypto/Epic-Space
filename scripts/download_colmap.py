#!/usr/bin/env python3
"""
scripts/download_colmap.py
Downloads and extracts the pre-built COLMAP Windows CUDA binary release.
"""

import os
import sys
import zipfile
import urllib.request
import subprocess

def download_and_extract():
    target_dir = os.path.abspath("colmap")
    zip_path = os.path.abspath("colmap.zip")

    # Candidate release URLs
    urls = [
        "https://github.com/colmap/colmap/releases/latest/download/colmap-x64-windows-cuda.zip",
        "https://github.com/colmap/colmap/releases/download/3.11.1/colmap-x64-windows-cuda.zip",
        "https://github.com/colmap/colmap/releases/download/3.10.0/colmap-x64-windows-cuda.zip",
        "https://github.com/colmap/colmap/releases/download/3.9.1/colmap-x64-windows-cuda.zip"
    ]

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
    }

    downloaded = False
    for url in urls:
        print(f"Attempting download from: {url}...")
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response, open(zip_path, 'wb') as out_file:
                total_size = response.getheader('Content-Length')
                total_bytes = int(total_size) if total_size else 0
                downloaded_bytes = 0
                block_size = 1024 * 1024  # 1 MB

                while True:
                    chunk = response.read(block_size)
                    if not chunk:
                        break
                    out_file.write(chunk)
                    downloaded_bytes += len(chunk)
                    if total_bytes > 0:
                        pct = (downloaded_bytes / total_bytes) * 100
                        print(f"\rDownloaded {downloaded_bytes / (1024*1024):.1f}/{total_bytes / (1024*1024):.1f} MB ({pct:.1f}%)", end="", flush=True)
                    else:
                        print(f"\rDownloaded {downloaded_bytes / (1024*1024):.1f} MB", end="", flush=True)

            print("\nDownload complete!")
            downloaded = True
            break
        except Exception as e:
            print(f"\nFailed to download from {url}: {e}")
            if os.path.exists(zip_path):
                os.remove(zip_path)

    if not downloaded:
        print("ERROR: Could not download COLMAP from any URL.")
        return 1

    print(f"Extracting {zip_path} to {target_dir}...")
    os.makedirs(target_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(target_dir)

    if os.path.exists(zip_path):
        os.remove(zip_path)

    print("COLMAP extracted successfully!")
    return 0

if __name__ == "__main__":
    sys.exit(download_and_extract())
