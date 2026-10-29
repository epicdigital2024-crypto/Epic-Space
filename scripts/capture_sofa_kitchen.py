import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

def main():
    art_dir = r"C:\Users\ROYSTON WILSON\.gemini\antigravity\brain\cadc8679-aa7c-4313-94c6-e26c0551b641"
    rep_dir = "reports/competition_verification"
    os.makedirs(rep_dir, exist_ok=True)
    os.makedirs(art_dir, exist_ok=True)

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--use-gl=angle")
    options.add_argument("--use-angle=swiftshader")
    options.add_argument("--window-size=1280,720")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get("http://localhost:8080/viewer/model.html")
        time.sleep(3)
        driver.execute_script("""
            window.setViewMode('walk');
            document.getElementById('walk-blocker').style.display = 'none';
        """)
        time.sleep(1)

        # 1. Sofa Context View (matching user's screenshot 1)
        driver.execute_script("""
            window.camera.position.set(0.20, 1.30, -0.60);
            window.camera.lookAt(-1.35, 0.55, -0.60);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_sofa_upgraded.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_sofa_upgraded.png"))
        print("Captured verify_sofa_upgraded.png")

        # 2. Sofa Close-up (showing cushions, tilted throw pillows, mandala medallions)
        driver.execute_script("""
            window.camera.position.set(-0.45, 0.95, -0.80);
            window.camera.lookAt(-1.50, 0.65, -0.80);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_sofa_cushions_detail.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_sofa_cushions_detail.png"))
        print("Captured verify_sofa_cushions_detail.png")

        # 3. Kitchen Entryway View (matching user's screenshot 2)
        driver.execute_script("""
            window.camera.position.set(-0.60, 1.35, 1.10);
            window.camera.lookAt(-0.95, 1.25, 3.20);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_kitchen_entryway_upgraded.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_kitchen_entryway_upgraded.png"))
        print("Captured verify_kitchen_entryway_upgraded.png")

        # 4. Inside Kitchen Corridor (showing countertop, sink, cabinets, downlights)
        driver.execute_script("""
            window.camera.position.set(-0.95, 1.35, 2.75);
            window.camera.lookAt(-0.75, 1.15, 3.60);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_kitchen_corridor_interior.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_kitchen_corridor_interior.png"))
        print("Captured verify_kitchen_corridor_interior.png")

        # 5. Top-down Floorplan Minimap
        driver.execute_script("window.setViewMode('top');")
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_minimap_updated.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_minimap_updated.png"))
        print("Captured verify_minimap_updated.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
