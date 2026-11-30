#!/usr/bin/env python3
"""
Epic Space - Stage 8: 3D Digital Twin Model & Walkthrough Web Server

Serves the solid 3D digital twin model and 360 walkthrough at:
http://localhost:8080/viewer/model.html
and http://localhost:8080/
"""

import http.server
import os
import sys
from urllib.parse import unquote, urlsplit

PORT = 8080

class DigitalTwinHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Force browser to never cache development assets
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def do_GET(self):
        parsed = urlsplit(self.path)
        clean_path = unquote(parsed.path)
        if any(seg.startswith('.') for seg in clean_path.split('/') if seg):
            self.send_error(404, "File not found")
            return
        # Root redirect to model.html
        if clean_path in ('/', '/index.html'):
            target = '/viewer/model.html' + (f'?{parsed.query}' if parsed.query else '')
            self.send_response(302)
            self.send_header('Location', target)
            self.end_headers()
            return
        super().do_GET()

def run_stage8_check():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    DigitalTwinHTTPHandler.extensions_map.update({
        '.js': 'text/javascript',
        '.mjs': 'text/javascript',
        '.glb': 'model/gltf-binary',
        '.gltf': 'model/gltf+json',
        '.splat': 'application/octet-stream',
        '.ply': 'application/octet-stream',
        '.json': 'application/json',
        '.wasm': 'application/wasm',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
    })
    
    print(f"\n=======================================================")
    print(f" EPIC SPACE - 3D ARCHITECTURAL DIGITAL TWIN VIEWER")
    print(f" Live URL: http://127.0.0.1:{PORT}/viewer/model.html")
    print(f" Direct Link: http://127.0.0.1:{PORT}/")
    print(f"=======================================================\n")
    print("Press Ctrl+C to stop the server once verified.")
    
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), DigitalTwinHTTPHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[Server] Stopped.")

if __name__ == "__main__":
    run_stage8_check()
