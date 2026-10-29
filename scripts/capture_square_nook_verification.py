import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

def main():
    art_dirs = [
        r"C:\Users\ROYSTON WILSON\.gemini\antigravity\brain\cadc8679-aa7c-4313-94c6-e26c0551b641",
        r"C:\Users\ROYSTON WILSON\.gemini\antigravity\brain\390f7799-0da2-4c92-90a8-1fff028696a7"
    ]
    rep_dir = "reports/competition_verification"
    os.makedirs(rep_dir, exist_ok=True)
    for ad in art_dirs:
        os.makedirs(ad, exist_ok=True)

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

        def save_all(fname):
            driver.save_screenshot(os.path.join(rep_dir, fname))
            for ad in art_dirs:
                driver.save_screenshot(os.path.join(ad, fname))
            print(f"Captured {fname}")

        # 1. Front View matching User Photo 2 (media_1793262743538_4d8e9e7c.png)
        # Showing the 3-sided square alcove ("square parts") with 90 deg right angles:
        # Screen-Left: Taupe curtain & Railway Clock
        # Center-Left: Fretwork screen with plush monkey
        # Center: Coastal Balcony Mural
        # Screen-Right: Solid plaster wall with white cantilevered table, corbels & spotlight canopy
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('crosshair').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            window.camera.position.set(0.70, 1.35, 0.35);
            window.camera.lookAt(0.60, 1.40, 2.55);
        """)
        time.sleep(1)
        save_all("verify_square_nook_front_matched.png")

        # 2. Same front view with minimap showing updated square nook and YZ screen
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
        """)
        time.sleep(1)
        save_all("verify_square_nook_radar.png")

        # 3. Direct Square Alcove Angle Inspection (showing right wall table, back wall mural, left wall screen)
        # All meeting at strict 90 degree right angles ("square parts") with zero black holes
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            window.camera.position.set(0.40, 1.30, 0.85);
            window.camera.lookAt(0.20, 1.35, 2.55);
        """)
        time.sleep(1)
        save_all("verify_square_nook_90deg_angles.png")

        # 4. View from User Photo 1 angle (media_1793262695197_e594b558.jpg)
        # Proving the black void is 100% eliminated by the solid plaster wall & continuous marble floor
        driver.execute_script("""
            window.camera.position.set(0.85, 1.30, 0.85);
            window.camera.lookAt(0.15, 1.25, 2.25);
        """)
        time.sleep(1)
        save_all("verify_photo1_fixed_no_void.png")

        # 5. Detail: Breakfast Nook Counter on Right Wall (white top, corbels, fresco, canopy with spotlights)
        driver.execute_script("""
            window.camera.position.set(0.45, 1.15, 1.40);
            window.camera.lookAt(-0.15, 1.15, 2.05);
        """)
        time.sleep(1)
        save_all("verify_breakfast_counter_detail.png")

        # 6. Detail: Cute White Plush Monkey Toy hugging the front post of the screen
        driver.execute_script("""
            window.camera.position.set(1.05, 1.85, 1.10);
            window.camera.lookAt(0.85, 2.05, 1.55);
        """)
        time.sleep(1)
        save_all("verify_plush_monkey_detail.png")

        # 7. Detail: Hallway Corridor, Pleated Taupe Curtain & Railway Station Clock
        driver.execute_script("""
            window.camera.position.set(1.10, 1.60, 1.35);
            window.camera.lookAt(1.35, 1.80, 2.45);
        """)
        time.sleep(1)
        save_all("verify_hallway_clock_curtain_detail.png")

        # 8. Sofa View matching User Reference Photo (media_1793257552222_7273887a.png)
        # Showing L-extension on the RIGHT, 3-seater on the LEFT, and coffee table in front
        driver.execute_script("""
            window.camera.position.set(-0.35, 1.45, -0.45);
            window.camera.lookAt(-1.55, 0.55, -0.45);
        """)
        time.sleep(1)
        save_all("verify_sofa_photo_matched.png")

        # 9. Top-down view showing clean minimap layout
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
            window.setViewMode('top');
        """)
        time.sleep(1)
        save_all("verify_minimap_top_view.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
