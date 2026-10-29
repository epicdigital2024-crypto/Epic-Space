@echo off
title Namma Space - 3D Digital Twin Viewer
echo ============================================================
echo   NAMMA SPACE: 3D DIGITAL TWIN COMPETITION VIEWER
echo ============================================================
echo Starting local server on http://localhost:8080...
echo Opening interactive WebGL walkthrough in default browser...
start "" http://localhost:8080/viewer/model.html
python -m http.server 8080
if %errorlevel% neq 0 (
    echo Python not found on standard path. Trying python3...
    python3 -m http.server 8080
)
pause
