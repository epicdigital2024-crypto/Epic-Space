import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

def capture_views():
    os.makedirs('reports/living_verification', exist_ok=True)
    os.makedirs('reports/living', exist_ok=True)

    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--use-gl=angle')
    options.add_argument('--use-angle=swiftshader')
    options.add_argument('--window-size=1280,720')
    driver = webdriver.Chrome(options=options)
    try:
        driver.get('http://localhost:8080/viewer/model.html')
        time.sleep(3)
        
        # 1. Perspective matching User Image 1: Entrance looking towards TV & Divider Screen
        driver.execute_script("""
            window.setViewMode('walk');
            document.getElementById('walk-blocker').style.display = 'none';
            window.camera.position.set(-1.65, 1.50, 1.45);
            window.camera.lookAt(1.0, 1.25, 0.2);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/living_verification/verify_view1_center_room.png')
        print("Captured verify_view1_center_room.png (Image 1 perspective)")

        # 2. Perspective matching User Image 2: Looking at relocated Entrance Door on North-West wall
        driver.execute_script("""
            window.camera.position.set(-0.60, 1.50, 0.70);
            window.camera.lookAt(-1.85, 1.40, 1.55);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/living_verification/verify_view2_entrance_door.png')
        driver.save_screenshot('reports/living/view_door.png')
        print("Captured verify_view2_entrance_door.png (Image 2 perspective)")

        # 3. Foyer partition screen & shoe bench
        driver.execute_script("""
            window.camera.position.set(-0.20, 1.50, 0.20);
            window.camera.lookAt(-1.45, 1.30, 0.70);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/living_verification/verify_view3_foyer_partition.png')
        print("Captured verify_view3_foyer_partition.png")

        # 4. Sideways 3D geometric teak fretwork room divider screen (anchored to East wall)
        driver.execute_script("""
            window.camera.position.set(0.20, 1.50, 0.10);
            window.camera.lookAt(1.35, 1.35, 0.90);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/living_verification/verify_view4_divider_screen.png')
        print("Captured verify_view4_divider_screen.png")

        # 5. Top-down Floorplan mode
        driver.execute_script("window.setViewMode('top');")
        time.sleep(1)
        driver.save_screenshot('reports/living_verification/verify_view5_floorplan_minimap.png')
        driver.save_screenshot('reports/living/view_floorplan.png')
        print("Captured verify_view5_floorplan_minimap.png")

        # 6. Dollhouse 3D mode
        driver.execute_script("window.setViewMode('model');")
        time.sleep(1)
        driver.save_screenshot('reports/living/view_dollhouse.png')
        print("Captured view_dollhouse.png")

        # 7. Collision Response & Corner Sliding Verification
        test_results = driver.execute_script("""
            const results = [];
            // Test 1: Diagonal movement into sofa corner (near foyer shoe bench)
            const pos1 = { x: -0.75, z: 0.50 };
            const nextX1 = -0.85, nextZ1 = 0.58; // diagonally towards sofa/foyer corner
            const res1 = applyAABBCollision(pos1, nextX1, nextZ1);
            results.push({ test: 'diagonal_sofa_foyer_corner', pos: pos1, res: res1, valid: res1.x !== undefined && !isNaN(res1.x) });

            // Test 2: Moving into East wall divider screen stile
            const pos2 = { x: 0.80, z: 0.90 };
            const nextX2 = 0.90, nextZ2 = 0.90; // directly into stile
            const res2 = applyAABBCollision(pos2, nextX2, nextZ2);
            results.push({ test: 'east_divider_collision', pos: pos2, res: res2, valid: res2.x <= 0.84 });

            // Test 3: Sprinted boundary clamp
            const pos3 = { x: 0.0, z: 2.0 };
            const nextX3 = 0.0, nextZ3 = 5.0; // far past north wall
            const res3 = applyAABBCollision(pos3, nextX3, nextZ3);
            results.push({ test: 'outer_boundary_clamp', pos: pos3, res: res3, valid: res3.z <= 2.35 });

            return results;
        """)
        print("Collision Tests:")
        for r in test_results:
            print(f"  {r['test']}: valid={r['valid']}, result={r['res']}")

    finally:
        driver.quit()

if __name__ == '__main__':
    capture_views()
