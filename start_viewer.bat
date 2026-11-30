@echo off
title Epic Space - 3D Digital Twin Viewer
echo ============================================================
echo   EPIC SPACE: 3D DIGITAL TWIN COMPETITION VIEWER
echo ============================================================
echo Starting local server on http://localhost:8080...
echo Opening interactive WebGL walkthrough in default browser...
start "" http://127.0.0.1:8080/viewer/model.html
python -m http.server 8080 --bind 127.0.0.1
if %errorlevel% neq 0 (
    echo Python not found on standard path. Trying python3...
    python3 -m http.server 8080 --bind 127.0.0.1
)
pause
