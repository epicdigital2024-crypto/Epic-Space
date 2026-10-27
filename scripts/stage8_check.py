#!/usr/bin/env python3
"""
Namma Space - Stage 8: Orientation Sanity Check Web Server

Serves the WebGL viewer at http://localhost:8080/viewer/index.html
to inspect the 3D scene, confirming:
- Floor is horizontal and at Y = 0.
- Up is +Y.
- 1m grid and 1m test cube verify correct metric scaling.
"""

import http.server
import socketserver
import os
import sys

PORT = 8080

def run_stage8_check(room_name: str = "living", config_path: str = "configs/project.yaml"):
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    Handler = http.server.SimpleHTTPRequestHandler
    Handler.extensions_map.update({
        '.splat': 'application/octet-stream',
        '.ply': 'application/octet-stream',
        '.json': 'application/json',
    })
    
    print(f"\n=======================================================")
    print(f" NAMMA SPACE - STAGE 8: ORIENTATION SANITY CHECK")
    print(f" Web viewer running at: http://localhost:{PORT}/viewer/index.html")
    print(f"=======================================================\n")
    print("Press Ctrl+C to stop the server once orientation is verified.")
    
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[Stage 8] Server stopped.")

if __name__ == "__main__":
    run_stage8_check()
