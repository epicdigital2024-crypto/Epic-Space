#!/usr/bin/env bash
echo "============================================================"
echo "  EPIC SPACE: 3D DIGITAL TWIN COMPETITION VIEWER"
echo "============================================================"
echo "Starting local server on http://localhost:8080..."
echo "Opening interactive WebGL walkthrough in default browser..."
if command -v xdg-open > /dev/null; then
    xdg-open "http://127.0.0.1:8080/viewer/model.html" >/dev/null 2>&1 &
elif command -v open > /dev/null; then
    open "http://127.0.0.1:8080/viewer/model.html" >/dev/null 2>&1 &
fi

python3 -m http.server 8080 --bind 127.0.0.1 || python -m http.server 8080 --bind 127.0.0.1
