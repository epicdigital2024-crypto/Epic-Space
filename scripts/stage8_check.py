#!/usr/bin/env python3
"""
Namma Space - Stage 8: 3D Digital Twin Model & Walkthrough Web Server

Serves the solid 3D digital twin model and 360 walkthrough at:
http://localhost:8080/viewer/model.html
and http://localhost:8080/
"""

import http.server
import socketserver
import os
import sys

PORT = 8080

class DigitalTwinHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Force browser to never cache development assets
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def do_GET(self):
        # Root redirect to model.html
        if self.path in ('/', '/index.html'):
            self.send_response(302)
            self.send_header('Location', '/viewer/model.html')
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
    print(f" NAMMA SPACE - 3D ARCHITECTURAL DIGITAL TWIN VIEWER")
    print(f" Live URL: http://localhost:{PORT}/viewer/model.html")
    print(f" Direct Link: http://localhost:{PORT}/")
    print(f"=======================================================\n")
    print("Press Ctrl+C to stop the server once verified.")
    
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer(("", PORT), DigitalTwinHTTPHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[Server] Stopped.")

if __name__ == "__main__":
    run_stage8_check()
