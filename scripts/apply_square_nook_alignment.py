#!/usr/bin/env python3
"""
Applies ground-truth spatial alignment to scripts/generate_competition_model.py:
- Right Wall of Square Alcove: X = -0.15m (with Breakfast Nook, corbels, canopy, fresco)
- Back Wall of Square Alcove: Z = 2.55m, X in [-0.15, 0.85m] (Coastal Mural)
- Left Partition of Square Alcove: X = 0.85m, Z in [1.55, 2.55m] (Screen with monkey)
- Hallway Corridor Passage: X in [0.85, 1.85m] at Z = 2.55m (with Taupe Curtain & Clock)
- East Wall: X = 1.85m (continuous solid wall with Sony TV Console)
- All skirtings and obstacles synchronized with zero voids!
"""

from pathlib import Path

def main():
    p = Path("scripts/generate_competition_model.py")
    with open(p, "r", encoding="utf-8") as f:
        code = f.read()

    # 1. Update Skirting (lines around skirt_north)
    skirt_target = """    # North skirting:
    # 1. West of kitchen opening (X in [x_min, -1.45])
    scene.add_geometry(build_textured_box([-1.45 - x_min, skirt_h, skirt_t], [(x_min + -1.45)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_west")
    # 2. Mid wall between kitchen and hallway corridor (X in [-0.45, 0.00])
    scene.add_geometry(build_textured_box([0.00 - (-0.45), skirt_h, skirt_t], [(-0.45 + 0.00)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_mid")
    # 3. Inside square breakfast alcove under coastal mural (X in [0.85, x_max])
    scene.add_geometry(build_textured_box([x_max - 0.85, skirt_h, skirt_t], [(0.85 + x_max)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_alcove")
    # East skirting (continuous along entire East wall from z_min to z_max)
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, z_max - z_min], [x_max - skirt_t/2, skirt_h/2, (z_min + z_max)/2], material=mat_walnut), node_name="skirt_east")"""

    skirt_replacement = """    # North skirting:
    # 1. West of kitchen opening (X in [x_min, -1.45])
    scene.add_geometry(build_textured_box([-1.45 - x_min, skirt_h, skirt_t], [(x_min + -1.45)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_west")
    # 2. Mid wall between kitchen and breakfast alcove (X in [-0.45, -0.15])
    scene.add_geometry(build_textured_box([-0.15 - (-0.45), skirt_h, skirt_t], [(-0.45 + -0.15)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_mid")
    # 3. Square alcove back wall under coastal mural (X in [-0.15, 0.85])
    scene.add_geometry(build_textured_box([0.85 - (-0.15), skirt_h, skirt_t], [(-0.15 + 0.85)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_alcove")
    # 4. Square alcove right wall under breakfast counter (Z in [1.55, 2.55] at X = -0.15)
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, 2.55 - 1.55], [-0.15 + skirt_t/2, skirt_h/2, (1.55 + 2.55)/2], material=mat_walnut), node_name="skirt_alcove_right_wall")
    # East skirting (continuous along entire East wall from z_min to z_max)
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, z_max - z_min], [x_max - skirt_t/2, skirt_h/2, (z_min + z_max)/2], material=mat_walnut), node_name="skirt_east")"""

    assert skirt_target in code, "Could not find skirt_target"
    code = code.replace(skirt_target, skirt_replacement)

    # 2. Update Section 4: Keep East Wall clean with TV Console
    sec4_target = """    # -------------------------------------------------------------
    # 4. East Wall (X = 1.85m): Plaster Wall, Sony TV Console & Square Breakfast Nook
    # -------------------------------------------------------------
    print("[4/12] Assembling continuous East wall, Sony TV console & square breakfast nook...")
    # Solid, continuous East plaster wall from z_min (-2.25m) to z_max (2.55m)
    # reverse_normal=False gives normal [-1, 0, 0] facing directly West into the room
    east_wall = build_textured_quad(
        p0=[x_max, z_min], p1=[x_max, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=((z_max - z_min) / 1.50, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(east_wall, node_name="east_wall_plaster")

    # Square Breakfast Nook on East Wall (Z in [1.55, 2.55m], facing West into alcove)
    # 1. Dark Walnut Overhead Canopy at top of East wall
    canopy_z0, canopy_z1 = 1.55, z_max
    canopy_dz = canopy_z1 - canopy_z0  # 1.00m
    canopy_cz = (canopy_z0 + canopy_z1) / 2.0  # 2.05m
    canopy_proj = 0.32  # Projects 32cm West from East wall
    canopy_cx = x_max - canopy_proj / 2.0  # 1.69m
    scene.add_geometry(
        build_textured_box([canopy_proj, 0.06, canopy_dz], [canopy_cx, 2.23, canopy_cz], material=mat_walnut),
        node_name="breakfast_overhead_canopy"
    )
    # 3 Recessed Spotlights underneath canopy
    for spot_z in [1.75, 2.05, 2.35]:
        scene.add_geometry(
            build_colored_cylinder(0.035, 0.012, [canopy_cx, 2.19, spot_z], material=mat_white_lacq),
            node_name=f"breakfast_canopy_spot_{spot_z:.2f}"
        )

    # 2. Tuscan Fresco Mural / Wall Panel on East Wall (between canopy and counter)
    fresco_z0, fresco_z1 = 1.62, 2.48
    nook_fresco = build_textured_quad(
        p0=[x_max - 0.005, fresco_z0], p1=[x_max - 0.005, fresco_z1],
        y0=0.96, y1=2.18,
        uv_scale=(1.0, 1.0),
        material=mat_nook,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(nook_fresco, node_name="breakfast_nook_fresco")
    # Thin walnut frame around fresco
    scene.add_geometry(build_textured_box([0.015, 0.03, fresco_z1 - fresco_z0], [x_max - 0.01, 2.18, (fresco_z0 + fresco_z1)/2.0], material=mat_walnut), node_name="fresco_frame_top")
    scene.add_geometry(build_textured_box([0.015, 0.03, fresco_z1 - fresco_z0], [x_max - 0.01, 0.96, (fresco_z0 + fresco_z1)/2.0], material=mat_walnut), node_name="fresco_frame_bot")
    scene.add_geometry(build_textured_box([0.015, 1.22, 0.03], [x_max - 0.01, 1.57, fresco_z0], material=mat_walnut), node_name="fresco_frame_s")
    scene.add_geometry(build_textured_box([0.015, 1.22, 0.03], [x_max - 0.01, 1.57, fresco_z1], material=mat_walnut), node_name="fresco_frame_n")

    # 3. Breakfast Nook Counter / Table Shelf (mounted on East wall at Y = 0.90m)
    table_z0, table_z1 = 1.60, 2.50
    table_dz = table_z1 - table_z0  # 0.90m
    table_cz = (table_z0 + table_z1) / 2.0  # 2.05m
    table_proj = 0.45  # 45cm cantilever depth projecting West
    table_cx = x_max - table_proj / 2.0  # 1.625m
    scene.add_geometry(
        build_textured_box([table_proj, 0.035, table_dz], [table_cx, 0.90, table_cz], material=mat_white_lacq),
        node_name="breakfast_counter_top"
    )
    # 2 Triangular Corbel Brackets supporting table from East wall
    for bz in [1.80, 2.30]:
        bracket = build_textured_box([0.35, 0.26, 0.045], [x_max - 0.18, 0.75, bz], material=mat_walnut)
        scene.add_geometry(bracket, node_name=f"breakfast_corbel_{bz:.2f}")

    # TV Entertainment Center: from z = -1.45 to 0.45 (centered at z = -0.50)"""

    sec4_replacement = """    # -------------------------------------------------------------
    # 4. East Wall (X = 1.85m): Plaster Wall & Sony Bravia TV Entertainment Unit
    # -------------------------------------------------------------
    print("[4/12] Assembling continuous East wall & Sony TV console...")
    # Solid, continuous East plaster wall from z_min (-2.25m) to z_max (2.55m)
    # reverse_normal=False gives normal [-1, 0, 0] facing directly West into the room
    east_wall = build_textured_quad(
        p0=[x_max, z_min], p1=[x_max, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=((z_max - z_min) / 1.50, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(east_wall, node_name="east_wall_plaster")

    # TV Entertainment Center: from z = -1.45 to 0.45 (centered at z = -0.50)"""

    assert sec4_target in code, "Could not find sec4_target"
    code = code.replace(sec4_target, sec4_replacement)

    # 3. Update Section 7 & 8: Square Breakfast Alcove and Hallway Corridor
    sec7_start = "    # -------------------------------------------------------------  \n    # 7. North Wall (Z = 2.55m): Coastal Mural on Back Wall of Square Alcove"
    # Find Section 7 start
    idx_s7 = code.find("    # 7. North Wall (Z = 2.55m): Coastal Mural on Back Wall of Square Alcove")
    assert idx_s7 != -1, "Could not find Section 7 start"
    # Find Section 8 end (where kitchen corridor ends at export)
    idx_export = code.find("    # -------------------------------------------------------------\n    # 11. Assembly & GLB Export")
    assert idx_export != -1, "Could not find Export section"

    new_sec7_8 = """    # 7. Square Breakfast Alcove (3-Sided Square Nook with 90 deg Right Angles)
    # -------------------------------------------------------------
    print("[7/12] Installing square breakfast alcove: Coastal mural, breakfast table & canopy...")
    nook_x0 = -0.15
    nook_x1 = 0.85  # Screen is at X = 0.85m
    nook_z0 = 1.55
    nook_z1 = z_max  # 2.55m
    nook_w = nook_x1 - nook_x0  # 1.00m exact square width
    nook_d = nook_z1 - nook_z0  # 1.00m exact square depth
    nook_cz = (nook_z0 + nook_z1) / 2.0  # 2.05m

    # 1. Back Wall of Alcove: Mediterranean Coastal Mural (North Wall, Z = 2.55m)
    mural_mesh = build_textured_quad(
        p0=[nook_x0, z_max], p1=[nook_x1, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_mural,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(mural_mesh, node_name="coastal_mural_wall")

    # Dark walnut moulding frame around coastal mural
    scene.add_geometry(build_textured_box([nook_w, 0.05, 0.025], [(nook_x0 + nook_x1)/2.0, ceiling_y - 0.025, z_max - 0.015], material=mat_walnut), node_name="mural_frame_top")
    scene.add_geometry(build_textured_box([0.05, ceiling_y, 0.025], [nook_x0 + 0.025, ceiling_y/2.0, z_max - 0.015], material=mat_walnut), node_name="mural_frame_left")
    scene.add_geometry(build_textured_box([0.05, ceiling_y, 0.025], [nook_x1 - 0.025, ceiling_y/2.0, z_max - 0.015], material=mat_walnut), node_name="mural_frame_right")

    # 2. Right Wall of Square Alcove (at X = -0.15m, Z in [1.55, 2.55m], Y in [0, 2.60m])
    # Solid, continuous plaster wall extending all the way to floor Y = 0.00m (ZERO VOIDS!)
    # reverse_normal=False gives normal [+1, 0, 0] facing East into the square alcove
    alcove_right_wall = build_textured_quad(
        p0=[nook_x0, nook_z0], p1=[nook_x0, nook_z1],
        y0=0.00, y1=ceiling_y,
        uv_scale=(nook_d / 1.20, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(alcove_right_wall, node_name="alcove_right_wall_plaster")

    # 3. Dark Walnut Overhead Canopy mounted on Right Wall (Y = 2.20m)
    canopy_dz = nook_d  # 1.00m
    canopy_proj = 0.32  # Projects 32cm East into alcove from X = -0.15m
    canopy_cx = nook_x0 + canopy_proj / 2.0  # 0.01m
    scene.add_geometry(
        build_textured_box([canopy_proj, 0.06, canopy_dz], [canopy_cx, 2.23, nook_cz], material=mat_walnut),
        node_name="breakfast_overhead_canopy"
    )
    # 3 Recessed Spotlights underneath canopy shining down
    for spot_z in [1.75, 2.05, 2.35]:
        scene.add_geometry(
            build_colored_cylinder(0.035, 0.012, [canopy_cx, 2.19, spot_z], material=mat_white_lacq),
            node_name=f"breakfast_canopy_spot_{spot_z:.2f}"
        )

    # 4. Tuscan Fresco Window Mural on Right Wall (facing East into alcove)
    fresco_z0, fresco_z1 = 1.62, 2.48
    nook_fresco = build_textured_quad(
        p0=[nook_x0 + 0.005, fresco_z0], p1=[nook_x0 + 0.005, fresco_z1],
        y0=0.96, y1=2.18,
        uv_scale=(1.0, 1.0),
        material=mat_nook,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(nook_fresco, node_name="breakfast_nook_fresco")
    # Thin walnut frame around fresco
    scene.add_geometry(build_textured_box([0.015, 0.03, fresco_z1 - fresco_z0], [nook_x0 + 0.01, 2.18, (fresco_z0 + fresco_z1)/2.0], material=mat_walnut), node_name="fresco_frame_top")
    scene.add_geometry(build_textured_box([0.015, 0.03, fresco_z1 - fresco_z0], [nook_x0 + 0.01, 0.96, (fresco_z0 + fresco_z1)/2.0], material=mat_walnut), node_name="fresco_frame_bot")
    scene.add_geometry(build_textured_box([0.015, 1.22, 0.03], [nook_x0 + 0.01, 1.57, fresco_z0], material=mat_walnut), node_name="fresco_frame_s")
    scene.add_geometry(build_textured_box([0.015, 1.22, 0.03], [nook_x0 + 0.01, 1.57, fresco_z1], material=mat_walnut), node_name="fresco_frame_n")

    # 5. Breakfast Nook Counter / Table Shelf (cantilevered from Right Wall at Y = 0.90m)
    table_z0, table_z1 = 1.60, 2.50
    table_dz = table_z1 - table_z0  # 0.90m
    table_proj = 0.45  # 45cm cantilever depth projecting East from X = -0.15m
    table_cx = nook_x0 + table_proj / 2.0  # 0.075m
    scene.add_geometry(
        build_textured_box([table_proj, 0.035, table_dz], [table_cx, 0.90, nook_cz], material=mat_white_lacq),
        node_name="breakfast_counter_top"
    )
    # 2 Triangular Corbel Brackets supporting table from Right Wall
    for bz in [1.80, 2.30]:
        bracket = build_textured_box([0.35, 0.26, 0.045], [nook_x0 + 0.175, 0.75, bz], material=mat_walnut)
        scene.add_geometry(bracket, node_name=f"breakfast_corbel_{bz:.2f}")

    # -------------------------------------------------------------
    # 8. Kitchen Doorway Opening & Hallway Corridor Passage Assembly
    # -------------------------------------------------------------
    print("[8/12] Building kitchen walkthrough & hallway corridor passage...")
    kitchen_x0, kitchen_x1 = -1.45, -0.45
    k_width = kitchen_x1 - kitchen_x0  # 1.00m generous passage width
    k_depth = 1.25                      # Deep 1.25m architectural passage into kitchen
    k_z_end = z_max + k_depth          # 3.80m
    k_cx = (kitchen_x0 + kitchen_x1) / 2.0  # -0.95m

    # North Wall Segments around Kitchen Opening
    # 1. Wall to left of kitchen opening (West)
    k_wall_w = build_textured_quad(p0=[x_min, z_max], p1=[kitchen_x0, z_max], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_wall_w, node_name="kitchen_wall_left")
    # 2. Lintel wall above kitchen opening (from Y=door_h=2.07m to ceiling_y=2.60m)
    k_lintel = build_textured_quad(p0=[kitchen_x0, z_max], p1=[kitchen_x1, z_max], y0=door_h, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_lintel, node_name="kitchen_lintel")
    # 3. Solid mid-wall between kitchen opening and square breakfast alcove (X: -0.45m to -0.15m)
    k_mid = build_textured_quad(p0=[kitchen_x1, z_max], p1=[nook_x0, z_max], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_mid, node_name="kitchen_wall_mid")

    # 4. 3D Architectural Door Casing Framing Kitchen Opening (at Z = z_max)
    k_casing_t = 0.045
    scene.add_geometry(build_textured_box([k_casing_t, door_h, 0.10], [kitchen_x0 + k_casing_t / 2.0, door_h / 2.0, z_max], material=mat_walnut), node_name="kitchen_casing_l")
    scene.add_geometry(build_textured_box([k_casing_t, door_h, 0.10], [kitchen_x1 - k_casing_t / 2.0, door_h / 2.0, z_max], material=mat_walnut), node_name="kitchen_casing_r")
    scene.add_geometry(build_textured_box([k_width, 0.045, 0.10], [k_cx, door_h + 0.0225, z_max], material=mat_walnut), node_name="kitchen_casing_top")

    # Room-Side Architrave Mouldings (projecting 1.5cm into living room at Z = z_max - 0.015m)
    k_arch_z = z_max - 0.015
    scene.add_geometry(build_textured_box([0.06, door_h + 0.05, 0.025], [kitchen_x0 - 0.03, (door_h + 0.05) / 2.0, k_arch_z], material=mat_walnut), node_name="kitchen_arch_l")
    scene.add_geometry(build_textured_box([0.06, door_h + 0.05, 0.025], [kitchen_x1 + 0.03, (door_h + 0.05) / 2.0, k_arch_z], material=mat_walnut), node_name="kitchen_arch_r")
    scene.add_geometry(build_textured_box([k_width + 0.14, 0.06, 0.025], [k_cx, door_h + 0.03, k_arch_z], material=mat_walnut), node_name="kitchen_arch_top")

    # Classical Plinth Blocks at base of architraves
    scene.add_geometry(build_textured_box([0.08, 0.12, 0.032], [kitchen_x0 - 0.03, 0.06, k_arch_z - 0.003], material=mat_walnut), node_name="kitchen_plinth_l")
    scene.add_geometry(build_textured_box([0.08, 0.12, 0.032], [kitchen_x1 + 0.03, 0.06, k_arch_z - 0.003], material=mat_walnut), node_name="kitchen_plinth_r")

    # Solid Dark Walnut Floor Threshold Sill across kitchen entrance
    scene.add_geometry(build_textured_box([k_width + 0.08, 0.014, 0.08], [k_cx, 0.007, z_max], material=mat_walnut), node_name="kitchen_threshold")

    # 5. Kitchen 3D Corridor Enclosure (Floor, Ceiling, Side Walls & Deep Interior)
    k_floor = build_horizontal_quad(x_range=[kitchen_x0, kitchen_x1], z_range=[z_max, k_z_end], y=0.00, material=mat_floor, double_sided=True)
    scene.add_geometry(k_floor, node_name="kitchen_alcove_floor")
    k_ceil = build_horizontal_quad(x_range=[kitchen_x0, kitchen_x1], z_range=[z_max, k_z_end], y=ceiling_y, material=mat_plaster, facing_down=True, double_sided=True)
    scene.add_geometry(k_ceil, node_name="kitchen_alcove_ceiling")
    scene.add_geometry(build_colored_cylinder(0.045, 0.012, [k_cx, ceiling_y - 0.01, 2.95], material=mat_white_lacq), node_name="kitchen_spotlight_1")
    scene.add_geometry(build_colored_cylinder(0.045, 0.012, [k_cx, ceiling_y - 0.01, 3.45], material=mat_white_lacq), node_name="kitchen_spotlight_2")
    k_side_w = build_textured_quad(p0=[kitchen_x0, z_max], p1=[kitchen_x0, k_z_end], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_side_w, node_name="kitchen_alcove_wall_w")
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, k_depth], [kitchen_x0 + skirt_t/2.0, skirt_h/2.0, (z_max + k_z_end)/2.0], material=mat_walnut), node_name="kitchen_skirt_w")
    scene.add_geometry(build_textured_box([0.015, 0.16, 0.10], [kitchen_x0 + 0.01, 1.20, 2.80], material=mat_white_lacq), node_name="kitchen_switch_panel")
    k_side_e = build_textured_quad(p0=[kitchen_x1, k_z_end], p1=[kitchen_x1, z_max], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_side_e, node_name="kitchen_alcove_wall_e")

    # Modular Kitchen Countertop & Cabinets along East Wall of kitchen
    k_counter_w = 0.35
    k_counter_l = 1.15
    k_counter_cz = 3.225
    k_counter_cx = kitchen_x1 - k_counter_w / 2.0
    scene.add_geometry(build_textured_box([k_counter_w, 0.04, k_counter_l], [k_counter_cx, 0.88, k_counter_cz], material=mat_speaker), node_name="kitchen_countertop")
    scene.add_geometry(build_textured_box([k_counter_w - 0.02, 0.78, k_counter_l], [k_counter_cx + 0.01, 0.47, k_counter_cz], material=mat_walnut), node_name="kitchen_lower_cabinets")
    scene.add_geometry(build_textured_box([k_counter_w - 0.05, 0.08, k_counter_l], [k_counter_cx + 0.025, 0.04, k_counter_cz], material=mat_speaker), node_name="kitchen_toe_kick")
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 2.90], material=mat_chrome), node_name="kitchen_handle_1")
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 3.25], material=mat_chrome), node_name="kitchen_handle_2")
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 3.60], material=mat_chrome), node_name="kitchen_handle_3")
    scene.add_geometry(build_textured_box([0.24, 0.02, 0.34], [k_counter_cx, 0.895, 3.20], material=mat_chrome), node_name="kitchen_sink_basin")
    scene.add_geometry(build_colored_cylinder(0.010, 0.20, [kitchen_x1 - 0.08, 1.00, 3.20], material=mat_chrome), node_name="kitchen_faucet_body")
    scene.add_geometry(build_textured_box([0.08, 0.014, 0.014], [kitchen_x1 - 0.12, 1.09, 3.20], material=mat_chrome), node_name="kitchen_faucet_spout")
    k_splash = build_textured_quad(p0=[kitchen_x1 - 0.002, 2.65], p1=[kitchen_x1 - 0.002, k_z_end], y0=0.90, y1=1.50, uv_scale=(2.0, 1.0), material=mat_white_lacq, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_splash, node_name="kitchen_tiled_splashback")
    scene.add_geometry(build_textured_box([0.28, 0.80, k_counter_l], [kitchen_x1 - 0.14, 1.90, k_counter_cz], material=mat_white_lacq), node_name="kitchen_upper_cabinets")
    scene.add_geometry(build_textured_box([0.26, 0.015, k_counter_l - 0.04], [kitchen_x1 - 0.14, 1.492, k_counter_cz], material=mat_cove_glow), node_name="kitchen_under_cabinet_light")
    k_back_wall = build_textured_quad(p0=[kitchen_x0 - 0.05, k_z_end], p1=[kitchen_x1 + 0.05, k_z_end], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_back_wall, node_name="kitchen_alcove_back_wall")
    kitchen_backdrop = build_textured_quad(p0=[kitchen_x0 - 0.02, k_z_end - 0.005], p1=[kitchen_x1 + 0.02, k_z_end - 0.005], y0=0.00, y1=ceiling_y, uv_scale=(1.0, 1.0), material=mat_kitchen, reverse_normal=True, double_sided=True)
    scene.add_geometry(kitchen_backdrop, node_name="kitchen_interior_backdrop")

    # -------------------------------------------------------------
    # Hallway Corridor Passage (X in [0.85, 1.85m]) with Curtain & Railway Clock
    # -------------------------------------------------------------
    pass_x0, pass_x1 = nook_x1, x_max  # Spans from screen (X = 0.85m) to East wall (X = 1.85m)
    pass_w = pass_x1 - pass_x0  # 1.00m generous passage width
    pass_cx = (pass_x0 + pass_x1) / 2.0
    pass_h = 2.07
    corr_z_end = 3.80

    # Lintel wall above hallway opening (from Y=2.07 to 2.60m)
    pass_lintel = build_textured_quad(p0=[pass_x0, z_max], p1=[pass_x1, z_max], y0=pass_h, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(pass_lintel, node_name="hallway_lintel")

    # 3D Architectural Casing around hallway opening
    scene.add_geometry(build_textured_box([0.05, pass_h, 0.08], [pass_x0 + 0.025, pass_h / 2.0, z_max], material=mat_walnut), node_name="hallway_casing_l")
    scene.add_geometry(build_textured_box([0.05, pass_h, 0.08], [pass_x1 - 0.025, pass_h / 2.0, z_max], material=mat_walnut), node_name="hallway_casing_r")
    scene.add_geometry(build_textured_box([pass_w, 0.05, 0.08], [pass_cx, pass_h + 0.025, z_max], material=mat_walnut), node_name="hallway_casing_top")

    # Silver / Chrome Curtain Rod along X axis (across opening)
    rod_y = 2.12
    rod_z = z_max - 0.04
    c_rod = trimesh.creation.cylinder(radius=0.014, height=pass_w + 0.08, sections=16)
    c_rod.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    c_rod.apply_translation([pass_cx, rod_y, rod_z])
    c_rod.visual.material = mat_chrome
    scene.add_geometry(c_rod, node_name="passage_curtain_rod")

    # Finial end caps on curtain rod
    for fx in [pass_x0 - 0.04, pass_x1 + 0.04]:
        finial = trimesh.creation.cylinder(radius=0.022, height=0.025, sections=16)
        finial.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
        finial.apply_translation([fx, rod_y, rod_z])
        finial.visual.material = mat_chrome
        scene.add_geometry(finial, node_name=f"passage_curtain_finial_{fx:.2f}")

    # Metallic grommet rings along the curtain rod
    for gx in np.linspace(pass_x0 + 0.08, pass_x1 - 0.08, 8):
        ring = trimesh.creation.cylinder(radius=0.021, height=0.010, sections=16)
        ring.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
        ring.apply_translation([gx, rod_y, rod_z])
        ring.visual.material = mat_chrome
        scene.add_geometry(ring, node_name=f"passage_curtain_ring_{gx:.2f}")

    # 3D Pleated Taupe Curtain with authentic sinusoidal fold waves and botanical embroidery
    passage_curtain_mesh = build_pleated_curtain_mesh_x(
        x_range=[pass_x0, pass_x1],
        y_range=[0.06, rod_y],
        base_z=rod_z,
        pleat_amp=0.025,
        num_pleats=7,
        material=mat_curtain
    )
    scene.add_geometry(passage_curtain_mesh, node_name="passage_curtain")

    # Vintage Double-Sided Railway Station Clock on Wrought-Iron Scroll Bracket (Mounted near screen/left jamb)
    clock_jamb_x = pass_x0
    clock_cx = pass_x0 + 0.08
    clock_cy = 1.95
    clock_cz = z_max - 0.05
    clock_yaw_deg = 30.0  # Angled into living room for clear visibility

    # Wall mounting plate on casing
    scene.add_geometry(
        build_textured_box([0.02, 0.18, 0.045], [clock_jamb_x, clock_cy + 0.03, clock_cz], material=mat_speaker, color=[0.1, 0.1, 0.1, 1.0]),
        node_name="station_clock_mount_plate"
    )
    # Wrought-iron horizontal bracket arm extending into room
    scene.add_geometry(
        build_textured_box([0.018, 0.018, 0.14], [clock_cx, clock_cy + 0.10, clock_cz - 0.05], material=mat_speaker, color=[0.1, 0.1, 0.1, 1.0]),
        node_name="station_clock_bracket_arm"
    )
    # Wrought-iron scroll curve support
    scene.add_geometry(
        build_textured_box([0.014, 0.08, 0.09], [clock_cx, clock_cy + 0.05, clock_cz - 0.04], material=mat_speaker, color=[0.1, 0.1, 0.1, 1.0]),
        node_name="station_clock_bracket_scroll"
    )
    # Double-sided circular clock body cylinder angled towards living room
    clock_body = trimesh.creation.cylinder(radius=0.108, height=0.038, sections=36)
    clock_body.apply_transform(trimesh.transformations.rotation_matrix(np.radians(clock_yaw_deg), [0, 1, 0]))
    clock_body.apply_translation([clock_cx, clock_cy, clock_cz - 0.08])
    clock_body.visual.material = mat_speaker
    scene.add_geometry(clock_body, node_name="station_clock_body")

    # Front Clock Face Disk (Facing living room / Centre camera with clean polar UV dial)
    clock_face_s = build_circular_disk(
        radius=0.102,
        center=[
            clock_cx - 0.020 * np.sin(np.radians(clock_yaw_deg)),
            clock_cy,
            (clock_cz - 0.08) - 0.020 * np.cos(np.radians(clock_yaw_deg))
        ],
        rot_y_deg=clock_yaw_deg,
        reverse_normal=False,
        sections=36,
        material=mat_station_clock
    )
    scene.add_geometry(clock_face_s, node_name="station_clock_face_south")

    # Rear Clock Face Disk (Facing towards hallway corridor)
    clock_face_n = build_circular_disk(
        radius=0.102,
        center=[
            clock_cx + 0.020 * np.sin(np.radians(clock_yaw_deg)),
            clock_cy,
            (clock_cz - 0.08) + 0.020 * np.cos(np.radians(clock_yaw_deg))
        ],
        rot_y_deg=clock_yaw_deg + 180.0,
        reverse_normal=False,
        sections=36,
        material=mat_station_clock
    )
    scene.add_geometry(clock_face_n, node_name="station_clock_face_north")

    # 3D Hallway Walkthrough Corridor (North into house: Z from z_max=2.55m to 3.80m)
    c_floor = build_horizontal_quad(x_range=[pass_x0, pass_x1], z_range=[z_max, corr_z_end], y=0.00, uv_scale=(pass_w / 1.20, (corr_z_end - z_max) / 1.20), material=mat_floor, double_sided=True)
    scene.add_geometry(c_floor, node_name="corridor_floor")
    c_ceil = build_horizontal_quad(x_range=[pass_x0, pass_x1], z_range=[z_max, corr_z_end], y=ceiling_y, material=mat_plaster, facing_down=True, double_sided=True)
    scene.add_geometry(c_ceil, node_name="corridor_ceiling")
    c_wall_w = build_textured_quad(p0=[pass_x0, z_max], p1=[pass_x0, corr_z_end], y0=0.00, y1=ceiling_y, uv_scale=((corr_z_end - z_max) / 1.20, 1.0), material=mat_plaster, reverse_normal=False, double_sided=True)
    scene.add_geometry(c_wall_w, node_name="corridor_wall_west")
    c_wall_e = build_textured_quad(p0=[pass_x1, corr_z_end], p1=[pass_x1, z_max], y0=0.00, y1=ceiling_y, uv_scale=((corr_z_end - z_max) / 1.20, 1.0), material=mat_plaster, reverse_normal=False, double_sided=True)
    scene.add_geometry(c_wall_e, node_name="corridor_wall_east")
    # Corridor Door at End Wall
    c_leaf_w = 0.72
    c_leaf_h = 2.05
    c_door_cx = (pass_x0 + pass_x1) / 2.0
    c_end_wall = build_textured_quad(p0=[pass_x1, corr_z_end], p1=[pass_x0, corr_z_end], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=False, double_sided=True)
    scene.add_geometry(c_end_wall, node_name="corridor_end_wall")
    scene.add_geometry(build_textured_box([c_leaf_w, c_leaf_h, 0.035], [c_door_cx, c_leaf_h / 2.0 + 0.01, corr_z_end - 0.02], material=mat_corr_door), node_name="corridor_door_leaf")
    scene.add_geometry(build_textured_box([0.035, 0.12, 0.035], [c_door_cx - c_leaf_w / 2.0 + 0.08, 0.98, corr_z_end - 0.045], material=mat_brass), node_name="corridor_door_handle")
    scene.add_geometry(build_colored_cylinder(0.045, 0.012, [pass_cx, ceiling_y - 0.01, (z_max + corr_z_end) / 2.0], material=mat_white_lacq), node_name="corridor_spotlight")
"""

    code = code[:idx_s7] + new_sec7_8 + code[idx_export:]

    with open(p, "w", encoding="utf-8") as f:
        f.write(code)
    print("Updated scripts/generate_competition_model.py successfully.")

if __name__ == "__main__":
    main()
