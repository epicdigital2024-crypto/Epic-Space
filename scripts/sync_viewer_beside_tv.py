from pathlib import Path

def sync_viewer(path: Path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. OBSTACLES: Breakfast Nook Table Shelf on East Wall (beside TV!)
    old_obs = """      // Breakfast Nook Table Shelf (Right wall of alcove, Z: 1.60 to 2.50, X: -0.15 to 0.30)
      { xMin: -0.15, xMax:  0.30, zMin: 1.60, zMax: 2.50 }"""
    new_obs = """      // Breakfast Nook Table Shelf (East wall beside TV, Z: 1.55 to 2.55, X: 1.40 to 1.85)
      { xMin:  1.40, xMax:  1.85, zMin: 1.55, zMax: 2.55 }"""
    if old_obs in content:
        content = content.replace(old_obs, new_obs)
        print(f"Updated obstacles in {path.name}")

    # 2. Collision clamp: Hallway Corridor (X in [0.05, 0.80m], Z in [2.30, 3.65m])
    old_hall = """      // Check if navigating into North hallway corridor (X in [0.88, 1.82m], Z in [2.30, 3.65m])
      const inHallway = (nextX >= 0.88 && nextX <= 1.82 && nextZ > 2.30 && nextZ <= 3.65);
      // Check if navigating into Kitchen walkthrough corridor (X in [-1.35, -0.55m], Z in [2.30, 3.65m])
      const inKitchen = (nextX >= -1.35 && nextX <= -0.55 && nextZ > 2.30 && nextZ <= 3.65);
      let clampedX, clampedZ;
      if (inHallway) {
        clampedX = Math.max(0.90, Math.min(1.80, nextX));
        clampedZ = Math.max(2.30, Math.min(3.60, nextZ));
        return { x: clampedX, z: clampedZ };
      }"""
    new_hall = """      // Check if navigating into North hallway corridor (X in [0.05, 0.80m], Z in [2.30, 3.65m])
      const inHallway = (nextX >= 0.05 && nextX <= 0.80 && nextZ > 2.30 && nextZ <= 3.65);
      // Check if navigating into Kitchen walkthrough corridor (X in [-1.35, -0.55m], Z in [2.30, 3.65m])
      const inKitchen = (nextX >= -1.35 && nextX <= -0.55 && nextZ > 2.30 && nextZ <= 3.65);
      let clampedX, clampedZ;
      if (inHallway) {
        clampedX = Math.max(0.08, Math.min(0.77, nextX));
        clampedZ = Math.max(2.30, Math.min(3.60, nextZ));
        return { x: clampedX, z: clampedZ };
      }"""
    if old_hall in content:
        content = content.replace(old_hall, new_hall)
        print(f"Updated collision in {path.name}")

    # 3. Minimap corridor (X: 0.00 to 0.85, Z: 2.55 to 3.80m)
    old_cor = """      // Hallway Corridor Floor & Perimeter (North wall opening, X: 0.85 to 1.85, Z: 2.55 to 3.80m)
      const cor1 = toCanvas(0.85, 2.55);
      const cor2 = toCanvas(1.85, 3.80);
      minimapCtx.fillStyle = 'rgba(88, 166, 255, 0.12)';
      minimapCtx.fillRect(cor1.cx, cor1.cz, cor2.cx - cor1.cx, cor2.cz - cor1.cz);
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.0;
      minimapCtx.beginPath();
      const corW1 = toCanvas(0.85, 2.55);
      const corW2 = toCanvas(0.85, 3.80);
      const corE1 = toCanvas(1.85, 3.80);
      const corE2 = toCanvas(1.85, 2.55);
      minimapCtx.moveTo(corW1.cx, corW1.cz);
      minimapCtx.lineTo(corW2.cx, corW2.cz);
      minimapCtx.lineTo(corE1.cx, corE1.cz);
      minimapCtx.lineTo(corE2.cx, corE2.cz);
      minimapCtx.stroke();"""
    new_cor = """      // Hallway Corridor Floor & Perimeter (North wall opening, X: 0.00 to 0.85, Z: 2.55 to 3.80m)
      const cor1 = toCanvas(0.00, 2.55);
      const cor2 = toCanvas(0.85, 3.80);
      minimapCtx.fillStyle = 'rgba(88, 166, 255, 0.12)';
      minimapCtx.fillRect(cor1.cx, cor1.cz, cor2.cx - cor1.cx, cor2.cz - cor1.cz);
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.0;
      minimapCtx.beginPath();
      const corW1 = toCanvas(0.00, 2.55);
      const corW2 = toCanvas(0.00, 3.80);
      const corE1 = toCanvas(0.85, 3.80);
      const corE2 = toCanvas(0.85, 2.55);
      minimapCtx.moveTo(corW1.cx, corW1.cz);
      minimapCtx.lineTo(corW2.cx, corW2.cz);
      minimapCtx.lineTo(corE1.cx, corE1.cz);
      minimapCtx.lineTo(corE2.cx, corE2.cz);
      minimapCtx.stroke();"""
    if old_cor in content:
        content = content.replace(old_cor, new_cor)
        print(f"Updated minimap corridor in {path.name}")

    old_curtain = """      // Passage Taupe Curtain (North wall opening X: 0.85 to 1.85 at Z: 2.51)
      const pc1 = toCanvas(0.85, 2.51);
      const pc2 = toCanvas(1.85, 2.51);"""
    new_curtain = """      // Passage Taupe Curtain (North wall opening X: 0.00 to 0.85 at Z: 2.51)
      const pc1 = toCanvas(0.00, 2.51);
      const pc2 = toCanvas(0.85, 2.51);"""
    if old_curtain in content:
        content = content.replace(old_curtain, new_curtain)
        print(f"Updated minimap curtain in {path.name}")

    old_clock = """      // Railway Station Clock on Wrought-Iron Bracket (Left jamb X: 0.85, Z: 2.51)
      const clk = toCanvas(0.85, 2.51);"""
    new_clock = """      // Railway Station Clock on Wrought-Iron Bracket (Left jamb X: 0.00, Z: 2.51)
      const clk = toCanvas(0.00, 2.51);"""
    if old_clock in content:
        content = content.replace(old_clock, new_clock)
        print(f"Updated minimap clock in {path.name}")

    # Minimap Table Shelf (East wall, Z: 1.55 to 2.55, X: 1.40 to 1.85)
    old_table_mm = """      // Breakfast Nook Table Shelf (Right wall of alcove, Z: 1.60 to 2.50, X: -0.15 to 0.30)
      const bkt1 = toCanvas(-0.15, 1.60);
      const bkt2 = toCanvas(0.30, 2.50);"""
    new_table_mm = """      // Breakfast Nook Table Shelf (East wall beside TV, Z: 1.55 to 2.55, X: 1.40 to 1.85)
      const bkt1 = toCanvas(1.40, 1.55);
      const bkt2 = toCanvas(1.85, 2.55);"""
    if old_table_mm in content:
        content = content.replace(old_table_mm, new_table_mm)
        print(f"Updated minimap table in {path.name}")

    # Minimap Coastal Mural (North wall, X: 0.85 to 1.85)
    old_mural_mm = """      // Mediterranean Coastal Mural on Back Wall (Z = 2.55, X: -0.15 to 0.85)
      const mr1 = toCanvas(-0.15, 2.54);
      const mr2 = toCanvas(0.85, 2.54);"""
    new_mural_mm = """      // Mediterranean Coastal Mural on Back Wall (Z = 2.55, X: 0.85 to 1.85)
      const mr1 = toCanvas(0.85, 2.54);
      const mr2 = toCanvas(1.85, 2.54);"""
    if old_mural_mm in content:
        content = content.replace(old_mural_mm, new_mural_mm)
        print(f"Updated minimap mural in {path.name}")

    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)

sync_viewer(Path('viewer/model.html'))
sync_viewer(Path('viewer/index.html'))
