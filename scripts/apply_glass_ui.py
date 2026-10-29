# UI Upgrade Script for viewer/model.html and viewer/index.html
from pathlib import Path

glass_css = """
    :root {
      --glass-bg: rgba(14, 18, 28, 0.58);
      --glass-bg-hover: rgba(28, 36, 54, 0.68);
      --glass-bg-active: rgba(56, 189, 248, 0.22);
      --glass-border: rgba(255, 255, 255, 0.14);
      --glass-border-hover: rgba(255, 255, 255, 0.28);
      --glass-border-active: rgba(125, 211, 252, 0.65);
      --glass-blur: blur(28px) saturate(190%);
      --glass-shadow: 0 20px 50px -12px rgba(0, 0, 0, 0.55), inset 0 1px 1px 0 rgba(255, 255, 255, 0.20);
      --glass-shadow-sm: 0 10px 25px -8px rgba(0, 0, 0, 0.4), inset 0 1px 0 0 rgba(255, 255, 255, 0.18);
      --accent-cyan: #38bdf8;
      --accent-glow: rgba(56, 189, 248, 0.35);
      --text-primary: #f8fafc;
      --text-secondary: rgba(248, 250, 252, 0.68);
      --text-muted: rgba(248, 250, 252, 0.42);
      --radius-pill: 100px;
      --radius-card: 20px;
      --radius-btn: 12px;
      --ease-smooth: cubic-bezier(0.16, 1, 0.3, 1);
    }

    * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
    body {
      margin: 0; padding: 0; overflow: hidden;
      background: radial-gradient(ellipse at 50% 25%, #151c28 0%, #080b11 100%);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: var(--text-primary);
      user-select: none;
      letter-spacing: -0.01em;
    }
    #canvas-container {
      width: 100vw; height: 100vh; display: block; position: absolute; top: 0; left: 0;
    }

    /* Floating Glass Navigation Console Island */
    #info-panel {
      position: absolute; top: 20px; left: 24px;
      background: var(--glass-bg);
      border: 1px solid var(--glass-border);
      border-radius: var(--radius-card);
      padding: 16px 20px; max-width: 440px;
      backdrop-filter: var(--glass-blur);
      -webkit-backdrop-filter: var(--glass-blur);
      box-shadow: var(--glass-shadow);
      z-index: 900;
      transition: transform 0.4s var(--ease-smooth), opacity 0.4s var(--ease-smooth), max-height 0.4s var(--ease-smooth);
    }
    #info-panel:hover {
      border-color: var(--glass-border-hover);
      box-shadow: 0 24px 60px -12px rgba(0, 0, 0, 0.65), inset 0 1px 1px 0 rgba(255, 255, 255, 0.28);
    }

    .panel-header {
      display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;
    }
    .brand-title-wrap {
      display: flex; flex-direction: column; gap: 2px;
    }
    h2 {
      margin: 0; color: #fff; font-size: 17px; font-weight: 700;
      display: flex; align-items: center; gap: 8px; letter-spacing: -0.02em;
    }
    .brand-subtitle {
      font-size: 11px; color: var(--text-muted); font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase;
    }

    /* Sleek Pulsing Status Pill */
    .status-bar {
      display: flex; align-items: center; justify-content: space-between;
      margin: 4px 0 14px 0; padding: 7px 12px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: var(--radius-pill);
      font-size: 11.5px; color: var(--text-secondary);
    }
    .status-indicator {
      display: inline-flex; align-items: center; gap: 7px; font-weight: 600; color: #fff;
    }
    .pulse-dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: #34d399;
      box-shadow: 0 0 10px #34d399;
      animation: pulse-ring 2.4s infinite var(--ease-smooth);
    }
    @keyframes pulse-ring {
      0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.6); }
      70% { transform: scale(1.15); box-shadow: 0 0 0 8px rgba(52, 211, 153, 0); }
      100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(52, 211, 153, 0); }
    }
    .badge {
      display: inline-block; font-size: 11px; font-weight: 600;
      color: #34d399; letter-spacing: 0.02em;
    }
    .badge.success { color: #34d399; }
    .metric {
      color: #38bdf8; font-weight: 600;
    }

    .section-title {
      font-size: 10.5px; font-weight: 700; text-transform: uppercase;
      letter-spacing: 0.08em; color: var(--text-muted); margin: 12px 0 7px 0;
    }

    /* Glass Buttons & Dock Segmented Group */
    .btn-group {
      display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 6px;
    }
    button {
      background: rgba(255, 255, 255, 0.07);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: var(--text-secondary);
      padding: 7px 13px; border-radius: var(--radius-btn);
      font-size: 11.5px; font-weight: 600; font-family: inherit;
      cursor: pointer;
      backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
      box-shadow: inset 0 1px 0 0 rgba(255, 255, 255, 0.14);
      display: inline-flex; align-items: center; gap: 6px;
      transition: transform 0.3s var(--ease-smooth), background 0.25s ease, border-color 0.25s ease, color 0.25s ease, box-shadow 0.25s ease;
    }
    button:hover {
      background: var(--glass-bg-hover);
      border-color: var(--glass-border-hover);
      color: #fff;
      transform: translateY(-2px);
      box-shadow: 0 8px 20px -6px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.24);
    }
    button:active {
      transform: translateY(0) scale(0.98);
    }
    button.active {
      background: linear-gradient(135deg, rgba(56, 189, 248, 0.28), rgba(99, 102, 241, 0.32));
      border-color: var(--glass-border-active);
      color: #fff;
      box-shadow: 0 6px 20px -4px var(--accent-glow), inset 0 1px 1px 0 rgba(255, 255, 255, 0.35);
    }
    .btn-sop {
      background: rgba(56, 189, 248, 0.15);
      border-color: rgba(56, 189, 248, 0.35);
      color: #7dd3fc; font-weight: 600;
      border-radius: var(--radius-pill);
      padding: 5px 12px; font-size: 11px;
    }
    .btn-sop:hover {
      background: rgba(56, 189, 248, 0.28);
      border-color: rgba(56, 189, 248, 0.6);
      color: #fff;
    }
    .hotspot-btn {
      padding: 5px 11px; font-size: 11px;
      border-radius: var(--radius-pill);
      background: rgba(255, 255, 255, 0.05);
    }

    /* Minimal Floating Crosshair */
    #crosshair {
      position: absolute; top: 50%; left: 50%;
      width: 14px; height: 14px; transform: translate(-50%, -50%);
      pointer-events: none; z-index: 800; display: none;
    }
    #crosshair::before, #crosshair::after {
      content: ''; position: absolute; background: rgba(255, 255, 255, 0.85);
      box-shadow: 0 0 6px rgba(0, 0, 0, 0.6);
      border-radius: 2px;
    }
    #crosshair::before { top: 6px; left: 0; width: 14px; height: 2px; }
    #crosshair::after { top: 0; left: 6px; width: 2px; height: 14px; }

    /* Frosted Walkthrough Blocker (VisionOS Style) */
    #walk-blocker {
      position: absolute; top: 0; left: 0; width: 100vw; height: 100vh;
      background: rgba(8, 12, 20, 0.52);
      backdrop-filter: blur(24px) saturate(180%);
      -webkit-backdrop-filter: blur(24px) saturate(180%);
      display: none; flex-direction: column; align-items: center; justify-content: center;
      z-index: 850; cursor: pointer; text-align: center;
      transition: opacity 0.35s var(--ease-smooth);
    }
    #walk-blocker .instructions-card {
      background: rgba(18, 24, 38, 0.72);
      border: 1px solid rgba(255, 255, 255, 0.18);
      border-radius: 26px;
      padding: 28px 40px; max-width: 520px;
      box-shadow: 0 30px 80px -20px rgba(0, 0, 0, 0.8), inset 0 1px 1px rgba(255, 255, 255, 0.28);
      pointer-events: none;
      animation: modal-float-in 0.4s var(--ease-smooth);
    }
    @keyframes modal-float-in {
      from { transform: scale(0.94) translateY(12px); opacity: 0; }
      to { transform: scale(1) translateY(0); opacity: 1; }
    }
    #walk-blocker h3 {
      margin: 0 0 8px 0; color: #fff; font-size: 21px; font-weight: 700; letter-spacing: -0.02em;
    }
    #walk-blocker .keys-guide {
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px;
      margin: 18px 0; text-align: left; font-size: 13px; color: var(--text-secondary);
    }
    .key-badge {
      display: inline-block;
      background: rgba(255, 255, 255, 0.10);
      border: 1px solid rgba(255, 255, 255, 0.18);
      border-radius: 6px; padding: 3px 8px; font-weight: 600; font-family: inherit;
      color: #fff;
      box-shadow: 0 3px 8px rgba(0, 0, 0, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.25);
    }

    /* Glass Minimap Card */
    #minimap-card {
      position: absolute; bottom: 24px; right: 24px;
      background: var(--glass-bg);
      border: 1px solid var(--glass-border);
      border-radius: var(--radius-card);
      padding: 12px 14px;
      backdrop-filter: var(--glass-blur);
      -webkit-backdrop-filter: var(--glass-blur);
      box-shadow: var(--glass-shadow-sm);
      z-index: 900;
      transition: transform 0.3s var(--ease-smooth), border-color 0.3s ease;
    }
    #minimap-card:hover {
      border-color: var(--glass-border-hover);
      transform: translateY(-2px);
    }
    #minimap-title {
      font-size: 11px; font-weight: 700; color: #fff; margin-bottom: 8px;
      letter-spacing: 0.04em; text-transform: uppercase;
      display: flex; justify-content: space-between; align-items: center;
    }
    #minimap-canvas {
      display: block; border-radius: 12px; background: rgba(8, 12, 18, 0.65);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }

    /* Glass Coordinates HUD Pill */
    #hud {
      position: absolute; bottom: 24px; left: 24px;
      background: var(--glass-bg);
      border: 1px solid var(--glass-border);
      border-radius: var(--radius-pill);
      padding: 9px 18px; font-size: 12px; font-weight: 500;
      color: var(--text-secondary);
      backdrop-filter: var(--glass-blur);
      -webkit-backdrop-filter: var(--glass-blur);
      box-shadow: var(--glass-shadow-sm);
      z-index: 900; display: flex; gap: 16px;
      letter-spacing: -0.01em;
      transition: transform 0.3s var(--ease-smooth);
    }
    #hud:hover {
      transform: translateY(-2px);
      border-color: var(--glass-border-hover);
    }

    /* Cinematic Subtitle Banner */
    #cinematic-caption {
      display: none; position: fixed; bottom: 60px; left: 50%; transform: translateX(-50%);
      background: var(--glass-bg);
      border: 1px solid var(--glass-border);
      border-radius: var(--radius-card);
      padding: 12px 28px; text-align: center; z-index: 1500; pointer-events: none;
      backdrop-filter: var(--glass-blur); -webkit-backdrop-filter: var(--glass-blur);
      box-shadow: 0 16px 40px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.25);
      min-width: 360px;
      transition: opacity 0.3s var(--ease-smooth), transform 0.3s var(--ease-smooth);
    }
    #cinematic-title {
      font-weight: 700; font-size: 14px; color: #fff; letter-spacing: -0.01em; margin-bottom: 3px;
    }
    #cinematic-desc {
      font-size: 12px; color: var(--text-secondary);
    }

    /* Frosted Glass SOP Modal */
    #sop-modal-backdrop {
      position: absolute; top: 0; left: 0; width: 100vw; height: 100vh;
      background: rgba(8, 12, 20, 0.65);
      backdrop-filter: blur(24px) saturate(180%);
      -webkit-backdrop-filter: blur(24px) saturate(180%);
      display: none; align-items: center; justify-content: center;
      z-index: 2000;
      transition: opacity 0.3s var(--ease-smooth);
    }
    #sop-modal-content {
      background: rgba(18, 24, 38, 0.78);
      border: 1px solid rgba(255, 255, 255, 0.18);
      border-radius: 24px;
      width: 90%; max-width: 840px; max-height: 85vh;
      display: flex; flex-direction: column; overflow: hidden;
      box-shadow: 0 30px 80px -15px rgba(0, 0, 0, 0.85), inset 0 1px 0 rgba(255, 255, 255, 0.25);
      animation: modal-float-in 0.35s var(--ease-smooth);
    }
    #sop-modal-header {
      padding: 18px 24px; background: rgba(255, 255, 255, 0.04);
      border-bottom: 1px solid rgba(255, 255, 255, 0.10);
      display: flex; justify-content: space-between; align-items: center;
    }
    #sop-modal-header h3 { margin: 0; color: #fff; font-size: 17px; font-weight: 700; }
    #sop-close-btn {
      background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.12);
      font-size: 16px; color: var(--text-secondary);
      cursor: pointer; padding: 4px 10px; border-radius: 8px;
      transition: all 0.2s ease;
    }
    #sop-close-btn:hover { background: rgba(255, 255, 255, 0.18); color: #fff; }
    
    .sop-tabs {
      display: flex; background: rgba(0, 0, 0, 0.2);
      border-bottom: 1px solid rgba(255, 255, 255, 0.10);
      padding: 0 20px; gap: 6px; overflow-x: auto;
    }
    .sop-tab-btn {
      background: transparent; border: none; border-bottom: 2px solid transparent;
      border-radius: 0; padding: 12px 14px; font-size: 12px; color: var(--text-muted);
      box-shadow: none;
    }
    .sop-tab-btn.active {
      color: #38bdf8; border-bottom-color: #38bdf8; background: rgba(56, 189, 248, 0.08);
    }
    #sop-body {
      padding: 22px 28px; overflow-y: auto; font-size: 13.5px; line-height: 1.6; color: var(--text-secondary);
    }
    #sop-body table {
      width: 100%; border-collapse: collapse; margin: 14px 0; font-size: 12.5px;
    }
    #sop-body th, #sop-body td {
      border: 1px solid rgba(255, 255, 255, 0.10); padding: 9px 13px; text-align: left;
    }
    #sop-body th { background: rgba(255, 255, 255, 0.06); color: #fff; font-weight: 600; }
    #sop-body pre {
      background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.10);
      border-radius: 8px; padding: 12px 16px; font-family: ui-monospace, SFMono-Regular, monospace;
      font-size: 12px; overflow-x: auto;
    }

    @media (prefers-reduced-motion: reduce) {
      *, #info-panel, button, #minimap-card, #hud, #walk-blocker, #sop-modal-content {
        transition: none !important;
        animation: none !important;
      }
    }
"""

glass_html_ui = """  <!-- Canvas Viewport -->
  <div id="canvas-container"></div>

  <!-- FPS Reticle Crosshair -->
  <div id="crosshair"></div>

  <!-- Blocker Card for Entering FPS PointerLock -->
  <div id="walk-blocker" onclick="engagePointerLock()">
    <div class="instructions-card">
      <h3>🚶 Spatial Walkthrough</h3>
      <p style="color: var(--text-secondary); font-size: 13.5px; margin: 4px 0 16px 0;">
        Click anywhere to engage fluid first-person perspective navigation.
      </p>
      <div class="keys-guide">
        <div><span class="key-badge">W / ↑</span> Move Forward</div>
        <div><span class="key-badge">S / ↓</span> Move Backward</div>
        <div><span class="key-badge">A / ←</span> Strafe Left</div>
        <div><span class="key-badge">D / →</span> Strafe Right</div>
        <div><span class="key-badge">Shift</span> Sprint Movement</div>
        <div><span class="key-badge">Mouse</span> Fluid Camera Look</div>
        <div><span class="key-badge">ESC</span> Release Mouse / Menu</div>
        <div><span class="key-badge">Height</span> Eye Datum 1.50 m</div>
      </div>
      <button class="active" style="width: 100%; justify-content: center; padding: 12px; font-size: 13.5px; border-radius: var(--radius-pill); margin-top: 10px;">
        ▶ Start Roaming Experience
      </button>
    </div>
  </div>

  <!-- Top-Left Floating Glass Navigation Console Island -->
  <div id="info-panel">
    <div class="panel-header">
      <div class="brand-title-wrap">
        <h2>✦ Namma Space</h2>
        <span class="brand-subtitle">Living Room · 3D Spatial Walkthrough</span>
      </div>
      <button class="btn-sop" onclick="openSOPModal()">📋 Project Specs</button>
    </div>

    <div class="status-bar">
      <div class="status-indicator">
        <span class="pulse-dot"></span>
        <span id="status-badge" class="badge success">3D Digital Twin Active</span>
      </div>
      <span style="font-size: 11px; color: var(--text-muted);">Scale: 1:1 Ground-Truth</span>
    </div>

    <div class="section-title">Navigation Modes</div>
    <div class="btn-group">
      <button id="mode-walk" class="active" onclick="setViewMode('walk')">🚶 Walk (WASD)</button>
      <button id="mode-model" onclick="setViewMode('model')">🏛️ Orbit Dollhouse</button>
      <button id="mode-top" onclick="setViewMode('top')">📐 Floorplan</button>
      <button id="mode-cinematic" onclick="toggleCinematicTour()">🎬 Cinematic</button>
      <button id="mode-tour" onclick="startWalkthrough('centre')">📷 360° Pano</button>
    </div>

    <div class="section-title">Spatial Teleport Stations</div>
    <div class="btn-group">
      <button class="hotspot-btn" onclick="teleportToSpot('centre')">Center</button>
      <button class="hotspot-btn" onclick="teleportToSpot('front_middle')">Sofa Lounge</button>
      <button class="hotspot-btn" onclick="teleportToSpot('front_left')">Entrance Foyer</button>
      <button class="hotspot-btn" onclick="teleportToSpot('front_right')">South Curtains</button>
      <button class="hotspot-btn" onclick="teleportToSpot('back_middle')">Dining Alcove</button>
      <button class="hotspot-btn" onclick="teleportToSpot('back_left')">Kitchen Passage</button>
      <button class="hotspot-btn" onclick="teleportToSpot('back_right')">Hallway Corridor</button>
    </div>

    <div class="section-title">Tools & Overlays</div>
    <div class="btn-group">
      <button id="btn-grid" class="active" onclick="toggleFloorGrid()">1m Grid: ON</button>
      <button id="btn-cube" class="active" onclick="toggleCube()">1m Cube: ON</button>
      <button onclick="resetPlayerPos()">🔄 Reset Position</button>
    </div>
  </div>

  <!-- Bottom-Right Live Minimap -->
  <div id="minimap-card">
    <div id="minimap-title">
      <span>Floorplan Radar</span>
      <span style="font-size: 10px; color: var(--text-muted);">Scale: 1:40</span>
    </div>
    <canvas id="minimap-canvas" width="180" height="220"></canvas>
  </div>

  <!-- Cinematic Subtitle Banner -->
  <div id="cinematic-caption">
    <div id="cinematic-title"></div>
    <div id="cinematic-desc"></div>
  </div>

  <!-- Bottom-Left Coordinates HUD Pill -->
  <div id="hud">
    <span>Player: <b class="metric">X: <span id="camX">0.00</span> · Y: <span id="camY">1.50</span> · Z: <span id="camZ">0.00</span></b></span>
    <span>Eye: <b class="metric">1.50 m</b></span>
    <span>Floor: <b class="metric">0.00 m</b></span>
  </div>

  <!-- In-Viewer SOP Modal -->
  <div id="sop-modal-backdrop" onclick="closeSOPModal(event)">
    <div id="sop-modal-content" onclick="event.stopPropagation()">
      <div id="sop-modal-header">
        <h3>📋 Project Specifications & BIM Twin Architecture</h3>
        <button id="sop-close-btn" onclick="closeSOPModal()">✕</button>
      </div>
      <div class="sop-tabs">
        <button class="sop-tab-btn active" onclick="switchSOPTab('overview')">1. Overview</button>
        <button class="sop-tab-btn" onclick="switchSOPTab('hardware')">2. Equipment & Specs</button>
        <button class="sop-tab-btn" onclick="switchSOPTab('geometry')">3. 7-Station Geometry</button>
        <button class="sop-tab-btn" onclick="switchSOPTab('scale')">4. Metric Scale Anchoring</button>
        <button class="sop-tab-btn" onclick="switchSOPTab('qc')">5. QC Checklist</button>
      </div>
      <div id="sop-body">
        <!-- Content populated dynamically -->
      </div>
    </div>
  </div>
"""

def update_file(p: Path):
    with open(p, "r", encoding="utf-8") as f:
        content = f.read()

    # Replace <style>...</style>
    s_idx0 = content.find("<style>")
    s_idx1 = content.find("</style>")
    assert s_idx0 != -1 and s_idx1 != -1, f"Could not find <style> in {p}"
    
    # Replace body UI up to <script type="module">
    b_idx0 = content.find("<body>")
    sc_idx = content.find("<script type=\"module\">")
    assert b_idx0 != -1 and sc_idx != -1, f"Could not find body or script in {p}"

    new_content = (
        content[:s_idx0]
        + "<style>"
        + glass_css
        + "</style>"
        + content[s_idx1 + len("</style>"):b_idx0]
        + "<body>\n"
        + glass_html_ui
        + "\n  "
        + content[sc_idx:]
    )

    with open(p, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Successfully updated {p.name}")

if __name__ == "__main__":
    update_file(Path("viewer/model.html"))
    update_file(Path("viewer/index.html"))
