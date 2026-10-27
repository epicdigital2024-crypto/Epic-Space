[33mcommit 6dc77f751fc77852044f553e409076604767ff8b[m[33m ([m[1;36mHEAD[m[33m -> [m[1;32mmaster[m[33m)[m
Author: Namma Space Engineer <engineer@nammaspace.local>
Date:   Tue Oct 27 12:19:27 2026 +0530

    Scale Stage 4 from measured door height and fix SfM plot framing.
    
    Co-authored-by: Cursor <cursoragent@cursor.com>

[1mdiff --git a/reports/living/alignment_report.json b/reports/living/alignment_report.json[m
[1mindex ea80d3b..490f8dd 100644[m
[1m--- a/reports/living/alignment_report.json[m
[1m+++ b/reports/living/alignment_report.json[m
[36m@@ -1,17 +1,17 @@[m
 {[m
   "room_name": "living",[m
[31m-  "scale_source": "camera_height (approximate)",[m
[31m-  "scale_factor": 1.207858,[m
[31m-  "scale_uncertainty_pct": 15.99,[m
[31m-  "implied_distance_error_10m_m": 1.599,[m
[32m+[m[32m  "scale_source": "scale_refs.yaml (measured door height = 2.07 m)",[m
[32m+[m[32m  "scale_factor": 1.330073,[m
[32m+[m[32m  "scale_uncertainty_pct": 0.48,[m
[32m+[m[32m  "implied_distance_error_10m_m": 0.048,[m
   "camera_lens_height_m": 1.5,[m
   "camera_height_spread_pct": 15.63,[m
[31m-  "floor_plane_rms_cm": 3.85,[m
[31m-  "ceiling_height_m": 5.02,[m
[32m+[m[32m  "floor_plane_rms_cm": 4.24,[m
[32m+[m[32m  "ceiling_height_m": 5.52,[m
   "room_dimensions_m": {[m
[31m-    "width_x": 7.31,[m
[31m-    "length_z": 10.9,[m
[31m-    "height_y": 5.02[m
[32m+[m[32m    "width_x": 8.05,[m
[32m+[m[32m    "length_z": 12.01,[m
[32m+[m[32m    "height_y": 5.52[m
   },[m
   "floor_plane_normal_model": [[m
     0.0718,[m
[36m@@ -20,64 +20,64 @@[m
   ],[m
   "panoramas_metric_xyz": {[m
     "back_left": [[m
[31m-      -1.185,[m
[31m-      1.287,[m
[31m-      3.988[m
[32m+[m[32m      -1.305,[m
[32m+[m[32m      1.417,[m
[32m+[m[32m      4.391[m
     ],[m
     "back_middle": [[m
[31m-      -0.277,[m
[31m-      1.37,[m
[31m-      4.007[m
[32m+[m[32m      -0.305,[m
[32m+[m[32m      1.509,[m
[32m+[m[32m      4.412[m
     ],[m
     "back_right": [[m
[31m-      2.763,[m
[31m-      1.16,[m
[31m-      3.124[m
[32m+[m[32m      3.042,[m
[32m+[m[32m      1.278,[m
[32m+[m[32m      3.44[m
     ],[m
     "centre": [[m
[31m-      0.533,[m
[31m-      1.5,[m
[31m-      -0.438[m
[32m+[m[32m      0.586,[m
[32m+[m[32m      1.652,[m
[32m+[m[32m      -0.483[m
     ],[m
     "front_left": [[m
[31m-      -3.388,[m
[31m-      1.851,[m
[31m-      -3.301[m
[32m+[m[32m      -3.73,[m
[32m+[m[32m      2.039,[m
[32m+[m[32m      -3.635[m
     ],[m
     "front_middle": [[m
[31m-      -0.277,[m
[31m-      1.718,[m
[31m-      -3.211[m
[32m+[m[32m      -0.305,[m
[32m+[m[32m      1.892,[m
[32m+[m[32m      -3.536[m
     ],[m
     "front_right": [[m
[31m-      1.832,[m
[31m-      1.694,[m
[31m-      -4.168[m
[32m+[m[32m      2.017,[m
[32m+[m[32m      1.865,[m
[32m+[m[32m      -4.589[m
     ][m
   },[m
   "cross_check_status": "WARNING",[m
   "flags": [[m
[31m-    "Ceiling height 5.02m outside expected 2.4 - 3.2m range",[m
[32m+[m[32m    "Ceiling height 5.52m outside expected 2.4 - 3.2m range",[m
     "Camera height spread 15.6% exceeds 5% threshold"[m
   ],[m
   "visual_to_world_matrix": [[m
     [[m
[31m-      0.2733877407810906,[m
[31m-      0.6937339761826042,[m
[31m-      0.9502178636879857,[m
[31m-      0.10416998840360785[m
[32m+[m[32m      0.3010498308213081,[m
[32m+[m[32m      0.7639278029368455,[m
[32m+[m[32m      1.0463634041868457,[m
[32m+[m[32m      0.11471018157567973[m
     ],[m
     [[m
[31m-      0.08675503702588108,[m
[31m-      0.9609919202821688,[m
[31m-      -0.7265602299151133,[m
[31m-      1.5434999260998958[m
[32m+[m[32m      0.09553313965329163,[m
[32m+[m[32m      1.0582276081400697,[m
[32m+[m[32m      -0.8000755032852026,[m
[32m+[m[32m      1.6996753047429074[m
     ],[m
     [[m
[31m-      -1.1733091586331896,[m
[31m-      0.23270018142136914,[m
[31m-      0.16768398499920228,[m
[31m-      -0.2376495400661209[m
[32m+[m[32m      -1.2920276626099707,[m
[32m+[m[32m      0.25624539728387236,[m
[32m+[m[32m      0.18465069125346914,[m
[32m+[m[32m      -0.2616955450425811[m
     ],[m
     [[m
       0.0,[m
[1mdiff --git a/scripts/check_env.py b/scripts/check_env.py[m
[1mindex 07edde1..a59f766 100644[m
[1m--- a/scripts/check_env.py[m
[1m+++ b/scripts/check_env.py[m
[36m@@ -85,6 +85,8 @@[m [mdef check_colmap():[m
     colmap_bin = shutil.which("colmap")[m
     # Common local search paths[m
     search_dirs = [[m
[32m+[m[32m        os.path.abspath("colmap"),[m
[32m+[m[32m        os.path.abspath("colmap/bin"),[m
         r"C:\Program Files\COLMAP",[m
         r"C:\Program Files (x86)\COLMAP",[m
         r"C:\colmap",[m
[1mdiff --git a/scripts/download_colmap.py b/scripts/download_colmap.py[m
[1mnew file mode 100644[m
[1mindex 0000000..64c56e0[m
[1m--- /dev/null[m
[1m+++ b/scripts/download_colmap.py[m
[36m@@ -0,0 +1,76 @@[m
[32m+[m[32m#!/usr/bin/env python3[m
[32m+[m[32m"""[m
[32m+[m[32mscripts/download_colmap.py[m
[32m+[m[32mDownloads and extracts the pre-built COLMAP Windows CUDA binary release.[m
[32m+[m[32m"""[m
[32m+[m
[32m+[m[32mimport os[m
[32m+[m[32mimport sys[m
[32m+[m[32mimport zipfile[m
[32m+[m[32mimport urllib.request[m
[32m+[m[32mimport subprocess[m
[32m+[m
[32m+[m[32mdef download_and_extract():[m
[32m+[m[32m    target_dir = os.path.abspath("colmap")[m
[32m+[m[32m    zip_path = os.path.abspath("colmap.zip")[m
[32m+[m
[32m+[m[32m    # Candidate release URLs[m
[32m+[m[32m    urls = [[m
[32m+[m[32m        "https://github.com/colmap/colmap/releases/latest/download/colmap-x64-windows-cuda.zip",[m
[32m+[m[32m        "https://github.com/colmap/colmap/releases/download/3.11.1/colmap-x64-windows-cuda.zip",[m
[32m+[m[32m        "https://github.com/colmap/colmap/releases/download/3.10.0/colmap-x64-windows-cuda.zip",[m
[32m+[m[32m        "https://github.com/colmap/colmap/releases/download/3.9.1/colmap-x64-windows-cuda.zip"[m
[32m+[m[32m    ][m
[32m+[m
[32m+[m[32m    headers = {[m
[32m+[m[32m        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"[m
[32m+[m[32m    }[m
[32m+[m
[32m+[m[32m    downloaded = False[m
[32m+[m[32m    for url in urls:[m
[32m+[m[32m        print(f"Attempting download from: {url}...")[m
[32m+[m[32m        try:[m
[32m+[m[32m            req = urllib.request.Request(url, headers=headers)[m
[32m+[m[32m            with urllib.request.urlopen(req, timeout=30) as response, open(zip_path, 'wb') as out_file:[m
[32m+[m[32m                total_size = response.getheader('Content-Length')[m
[32m+[m[32m                total_bytes = int(total_size) if total_size else 0[m
[32m+[m[32m                downloaded_bytes = 0[m
[32m+[m[32m                block_size = 1024 * 1024  # 1 MB[m
[32m+[m
[32m+[m[32m                while True:[m
[32m+[m[32m                    chunk = response.read(block_size)[m
[32m+[m[32m                    if not chunk:[m
[32m+[m[32m                        break[m
[32m+[m[32m                    out_file.write(chunk)[m
[32m+[m[32m                    downloaded_bytes += len(chunk)[m
[32m+[m[32m                    if total_bytes > 0:[m
[32m+[m[32m                        pct = (downloaded_bytes / total_bytes) * 100[m
[32m+[m[32m                        print(f"\rDownloaded {downloaded_bytes / (1024*1024):.1f}/{total_bytes / (1024*1024):.1f} MB ({pct:.1f}%)", end="", flush=True)[m
[32m+[m[32m                    else:[m
[32m+[m[32m                        print(f"\rDownloaded {downloaded_bytes / (1024*1024):.1f} MB", end="", flush=True)[m
[32m+[m
[32m+[m[32m            print("\nDownload complete!")[m
[32m+[m[32m            downloaded = True[m
[32m+[m[32m            break[m
[32m+[m[32m        except Exception as e:[m
[32m+[m[32m            print(f"\nFailed to download 