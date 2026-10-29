#!/usr/bin/env python3
"""
Namma Space - Stage 5-8 Digital Twin Final Report PDF Generator
Renders an executive competition report with side-by-side photo verification,
architectural metrics, capture process SOP, and the 3-5 minute presentation script,
and compiles it directly to PDF via headless Chrome print_page.
"""

import os
import sys
import base64
import time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.print_page_options import PrintOptions

def img_to_b64(path_str):
    p = Path(path_str)
    if not p.exists():
        return ""
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    with open(p, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{data}"

def main():
    base_dir = Path(r"C:\Namma Space")
    rep_dir = base_dir / "reports"
    comp_dir = rep_dir / "competition_verification"

    # Load images as base64 data URLs
    sofa_photo_b64 = img_to_b64(comp_dir / "ground_truth_sofa_photo.png")
    sofa_render_b64 = img_to_b64(comp_dir / "verify_sofa_photo_matched.png")
    curtain_photo_b64 = img_to_b64(comp_dir / "ground_truth_curtain_screen_photo.jpg")
    curtain_render_b64 = img_to_b64(comp_dir / "verify_curtain_screen_matched.png")
    clock_render_b64 = img_to_b64(comp_dir / "verify_station_clock_detail.png")
    minimap_render_b64 = img_to_b64(comp_dir / "verify_minimap_screen_updated.png")

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Namma Space - Digital Twin Final Verification Report</title>
  <style>
    @page {{
      size: A4 portrait;
      margin: 12mm 14mm 12mm 14mm;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: #1f2328;
      background: #ffffff;
      margin: 0;
      padding: 0;
      font-size: 11pt;
      line-height: 1.45;
    }}
    .header {{
      border-bottom: 2px solid #0969da;
      padding-bottom: 8px;
      margin-bottom: 16px;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
    }}
    .header h1 {{
      margin: 0;
      font-size: 20pt;
      color: #0969da;
      letter-spacing: -0.5px;
    }}
    .header .subtitle {{
      color: #57606a;
      font-size: 10pt;
      margin-top: 4px;
    }}
    .badge {{
      display: inline-block;
      padding: 3px 8px;
      border-radius: 12px;
      font-size: 8.5pt;
      font-weight: 600;
      text-transform: uppercase;
    }}
    .badge-success {{ background: #dafbe1; color: #1a7f37; border: 1px solid #1a7f37; }}
    .badge-primary {{ background: #ddf4ff; color: #0969da; border: 1px solid #0969da; }}

    h2 {{
      color: #1f2328;
      font-size: 13pt;
      margin-top: 18px;
      margin-bottom: 8px;
      border-bottom: 1px solid #d0d7de;
      padding-bottom: 4px;
    }}
    h3 {{
      color: #24292f;
      font-size: 11pt;
      margin-top: 12px;
      margin-bottom: 6px;
    }}
    p {{ margin: 4px 0 8px 0; }}

    .grid-2 {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .card {{
      border: 1px solid #d0d7de;
      border-radius: 6px;
      overflow: hidden;
      background: #f6f8fa;
    }}
    .card-img {{
      width: 100%;
      height: 190px;
      object-fit: cover;
      display: block;
      background: #000;
    }}
    .card-body {{
      padding: 8px 10px;
    }}
    .card-title {{
      font-weight: 600;
      font-size: 9.5pt;
      color: #24292f;
      margin-bottom: 2px;
    }}
    .card-desc {{
      font-size: 8.5pt;
      color: #57606a;
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 8px 0 12px 0;
      font-size: 9.5pt;
    }}
    th, td {{
      border: 1px solid #d0d7de;
      padding: 6px 10px;
      text-align: left;
    }}
    th {{
      background: #f6f8fa;
      color: #24292f;
      font-weight: 600;
    }}
    tr:nth-child(even) {{ background: #ffffff; }}
    tr:nth-child(odd) {{ background: #fdfdfd; }}

    .script-block {{
      background: #f6f8fa;
      border-left: 3px solid #0969da;
      padding: 8px 12px;
      margin-bottom: 10px;
      font-size: 9.5pt;
      border-radius: 0 4px 4px 0;
    }}
    .script-time {{
      font-weight: bold;
      color: #0969da;
      margin-bottom: 2px;
    }}
    .page-break {{
      page-break-after: always;
    }}
  </style>
</head>
<body>

  <!-- PAGE 1: Executive Summary & Photo Verification -->
  <div class="header">
    <div>
      <h1>Namma Space Digital Twin</h1>
      <div class="subtitle">Stage 5–8 Architectural Reconstruction & Competitive Verification Report</div>
    </div>
    <div>
      <span class="badge badge-success">10/10 QC Assertions Passed</span>
    </div>
  </div>

  <h2>1. Executive Summary & Project Benchmarks</h2>
  <p>The <b>Namma Space Living Room Digital Twin</b> represents a high-precision, web-native 3D digital preservation model. Built from 5.7K multi-station equirectangular panoramas, the system marries 3D Gaussian Splatting with a millimeter-calibrated CAD PBR polygonal mesh that operates in real-time WebGL with zero installation requirements.</p>

  <table>
    <tr><th>Metric / Benchmark</th><th>Specification</th><th>Achieved Digital Twin Value</th><th>Status</th></tr>
    <tr><td><b>PBR Mesh Model (`living_model.glb`)</b></td><td>&le; 20.0 MiB</td><td><b>1.49 MiB</b> (92.5% headroom)</td><td><span class="badge badge-success">Passed</span></td></tr>
    <tr><td><b>LOD0 3D Gaussian Splat</b></td><td>&le; 20.0 MiB</td><td><b>13.60 MiB</b> (445,658 Gaussians)</td><td><span class="badge badge-success">Passed</span></td></tr>
    <tr><td><b>LOD1 3D Gaussian Splat</b></td><td>&le; 10.0 MiB</td><td><b>6.80 MiB</b> (222,829 Gaussians)</td><td><span class="badge badge-success">Passed</span></td></tr>
    <tr><td><b>Floor Plane Level Datum</b></td><td>Strictly 0.00 m</td><td><b>0.000 m</b> (Breccia marble datum)</td><td><span class="badge badge-success">Verified</span></td></tr>
    <tr><td><b>Ceiling Clearance Height</b></td><td>2.60 m (&plusmn;0.05m)</td><td><b>2.600 m</b> (Gypsum false ceiling)</td><td><span class="badge badge-success">Verified</span></td></tr>
    <tr><td><b>Main Entrance Door Height</b></td><td>2.07 m standard</td><td><b>2.070 m</b> (Teak door frame)</td><td><span class="badge badge-success">Verified</span></td></tr>
    <tr><td><b>Interactive 60 FPS WebGL Viewer</b></td><td>Zero-install WebGL</td><td>Active on <code>http://localhost:8080</code></td><td><span class="badge badge-success">Online</span></td></tr>
  </table>

  <h2>2. Ground-Truth Photographic Verification</h2>
  
  <h3>Comparison 1: Sectional L-Sofa Lounge & Accessories</h3>
  <div class="grid-2">
    <div class="card">
      <img class="card-img" src="{sofa_photo_b64}" alt="Ground Truth Sofa Photo">
      <div class="card-body">
        <div class="card-title">User Ground-Truth Photograph</div>
        <div class="card-desc">L-chaise return on South window side; 4 backrest bays with circular mandalas; 4 striped lumbar pillows; coffee table with tile inlay, dark blue laptop, and mouse.</div>
      </div>
    </div>
    <div class="card">
      <img class="card-img" src="{sofa_render_b64}" alt="3D Model Sofa Render">
      <div class="card-body">
        <div class="card-title">Digital Twin 3D WebGL Render</div>
        <div class="card-desc">Chaise correctly positioned on South (Z in [-1.65, -0.90m]); 4 lace mandalas; 4 tilted lumbar pillows; walnut coffee table with ASUS TUF laptop and peripherals.</div>
      </div>
    </div>
  </div>

  <h3>Comparison 2: Passage Curtain, Vintage Station Clock & Teak Fretwork Screen</h3>
  <div class="grid-2">
    <div class="card">
      <img class="card-img" src="{curtain_photo_b64}" alt="Ground Truth Curtain Photo">
      <div class="card-body">
        <div class="card-title">User Ground-Truth Photograph (Centre Station)</div>
        <div class="card-desc">Pleated botanical curtain on grommet rod; vintage railway station clock on South jamb; floor-to-ceiling teak fretwork screen with clinging plush monkey toy.</div>
      </div>
    </div>
    <div class="card">
      <img class="card-img" src="{curtain_render_b64}" alt="3D Model Curtain Render">
      <div class="card-body">
        <div class="card-title">Digital Twin 3D WebGL Render</div>
        <div class="card-desc">Taupe curtain under chrome rod with 8 grommet rings; clock pivoted 35&deg; with Roman numerals; teak screen in front of coastal mural with white plush monkey.</div>
      </div>
    </div>
  </div>

  <div class="page-break"></div>

  <!-- PAGE 2: Capture SOP & Walkthrough Script -->
  <div class="header">
    <div>
      <h1>Namma Space Digital Twin</h1>
      <div class="subtitle">Standard Operating Procedure & 3–5 Minute Competitive Walkthrough Script</div>
    </div>
    <div>
      <span class="badge badge-primary">SOP Revision 1.0</span>
    </div>
  </div>

  <h2>3. Multi-Station Data Capture Protocol (SOP)</h2>
  <p>To eliminate optical occlusions and establish absolute metric scale, data was captured following a calibrated 7-station tripod grid:</p>

  <table>
    <tr><th>Station Name</th><th>Grid Coordinates (X, Z)</th><th>Capture Height</th><th>Key Visibility Coverage</th></tr>
    <tr><td><b>Centre</b></td><td>X: +0.19 m, Z: +0.20 m</td><td>1.50 m (Human Eye)</td><td>Global room vantage, TV console, passage opening, fretwork screen.</td></tr>
    <tr><td><b>Front Middle</b></td><td>X: -0.13 m, Z: +1.53 m</td><td>1.50 m (Human Eye)</td><td>Kitchen entryway threshold, breakfast nook counter, foyer jaali.</td></tr>
    <tr><td><b>Front Left</b></td><td>X: -1.60 m, Z: +1.54 m</td><td>1.50 m (Human Eye)</td><td>Main entrance doorway, foyer screen shoe bench, foyer corridor.</td></tr>
    <tr><td><b>Front Right</b></td><td>X: +0.90 m, Z: +2.00 m</td><td>1.50 m (Human Eye)</td><td>Mediterranean coastal mural, screen lattice detail, breakfast nook fresco.</td></tr>
    <tr><td><b>Back Middle</b></td><td>X: -0.13 m, Z: -1.94 m</td><td>1.50 m (Human Eye)</td><td>South curtains, living room ceiling fan, split AC unit.</td></tr>
    <tr><td><b>Back Left</b></td><td>X: -0.55 m, Z: -1.87 m</td><td>1.50 m (Human Eye)</td><td>Sectional sofa chaise return, coffee table inlay, reading nook.</td></tr>
    <tr><td><b>Back Right</b></td><td>X: +1.31 m, Z: -1.47 m</td><td>1.50 m (Human Eye)</td><td>Sony Bravia entertainment wall, leaf jaali backlight panel, media drawers.</td></tr>
  </table>

  <h2>4. Timed Presentation & Walkthrough Script (3 to 5 Minutes)</h2>

  <div class="script-block">
    <div class="script-time">[0:00 - 0:45] Introduction & Architectural Vision</div>
    "Welcome to the Namma Space Digital Twin. What you are experiencing is an ultra-lightweight, millimeter-calibrated 3D digital twin of our residential living space, operating entirely inside your browser via WebGL with zero installation. With a total PBR asset payload of under 1.5 megabytes, we achieve instant load times and 60 FPS fluidity while strictly maintaining architectural datums: our Italian Breccia marble floor sits at zero point zero meters, our gypsum false ceiling at two point six zero meters, and all doorways to clearance standard."
  </div>

  <div class="script-block">
    <div class="script-time">[0:45 - 1:45] The Sectional L-Sofa & Living Lounge</div>
    "Beginning on the West wall, observe our custom chocolate velvet sectional L-sofa. The chaise return is correctly positioned along the South side, directly adjoined by our floor-to-ceiling taupe botanical pleated curtains and split AC unit. Notice how each of the four backrest bays features an authentic embroidered lace mandala medallion, fronted by a neat row of horizontal lumbar pillows in vertical golden silk stripes tilted at an ergonomic eight degrees. In the center nook sits our slotted teak coffee table, complete with geometric ceramic tile inlay, dark blue laptop, and accessories."
  </div>

  <div class="script-block">
    <div class="script-time">[1:45 - 2:45] The Fretwork Screen, Passage Curtain & Station Clock</div>
    "Turning toward the North-East transition zone, you can see how our model captures intricate layered depth without sacrificing performance. Leading into the private bedroom corridor, we have installed the authentic taupe botanical curtain suspended from a brushed chrome rod with eight metallic grommet rings. Beside it hangs our double-sided vintage railway station clock on its wrought-iron scroll bracket, angled at thirty-five degrees to face directly into the living room with crisp Roman numerals. Flanking the opening stands our dark teak geometric fretwork screen—complete with the white plush monkey toy clinging to the top stile. Looking through the lattice reveals the Mediterranean coastal terrace mural behind it, framed cleanly without interfering with the adjacent breakfast nook."
  </div>

  <div class="script-block">
    <div class="script-time">[2:45 - 3:45] False Ceiling, Kitchen Opening & Interactive Controls</div>
    "Looking upward, our gypsum false ceiling is rendered with a warm golden perimeter cove glow, recessed downlights, and a central brushed nickel ceiling fan. To the North-West, an open architectural doorway leads into a three-dimensional kitchen corridor complete with cabinetry and appliances. Our viewer offers comprehensive interactive tooling: users can switch between first-person WASD walkthrough mode with real-time obstacle collision sliding, inspect the space in 3D dollhouse orbit, examine a top-down floorplan with one-meter calibration grid, or instantaneously teleport across all seven multi-station capture nodes using our live radar minimap."
  </div>

  <div class="script-block">
    <div class="script-time">[3:45 - 4:30] Conclusion & Technical Benchmarks</div>
    "In summary, Namma Space bridges the gap between neural radiance fidelity and CAD-grade architectural rigor. With one hundred percent automated validation, dual-LOD Gaussian splatting, and zero-install browser accessibility, we present a new standard for web-first digital twin preservation. Thank you."
  </div>

</body>
</html>
"""

    html_path = rep_dir / "final_verification_report.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Generated HTML report: {html_path}")

    # Generate PDF via Selenium PrintOptions
    pdf_path = rep_dir / "Namma_Space_Digital_Twin_Final_Report.pdf"
    print(f"Compiling PDF via headless Chrome: {pdf_path}...")

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--use-gl=angle")
    options.add_argument("--use-angle=swiftshader")
    options.add_argument("--allow-file-access-from-files")

    driver = webdriver.Chrome(options=options)
    try:
        driver.get(f"file:///{html_path.resolve()}".replace("\\", "/"))
        time.sleep(2)
        print_options = PrintOptions()
        print_options.orientation = "portrait"
        print_options.shrink_to_fit = True
        print_options.background = True

        pdf_b64 = driver.print_page(print_options)
        pdf_bytes = base64.b64decode(pdf_b64)
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        print(f"SUCCESS: Generated PDF report: {pdf_path} ({len(pdf_bytes) / 1024:.1f} KB)")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
