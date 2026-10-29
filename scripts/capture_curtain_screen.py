import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

def main():
    art_dirs = [
        r"C:\Users\ROYSTON WILSON\.gemini\antigravity\brain\cadc8679-aa7c-4313-94c6-e26c0551b641"
    ]
    rep_dir = "reports/competition_verification"
    os.makedirs(rep_dir, exist_ok=True)
    for ad in art_dirs:
        os.makedirs(ad, exist_ok=True)

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,720")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get("http://localhost:8080/viewer/model.html")
        time.sleep(3)
        driver.execute_script("""
            window.setViewMode('walk');
            const wb = document.getElementById('walk-blocker');
            if (wb) wb.style.display = 'none';
        """)
        time.sleep(1)

        def save_all(fname):
            p_rep = os.path.join(rep_dir, fname)
            driver.save_screenshot(p_rep)
            for ad in art_dirs:
                driver.save_screenshot(os.path.join(ad, fname))
            print(f"Captured {fname}")

        # 1. Perspective matching user photo media_1793269234331_dc2ca0ba.jpg
        # Standing at Centre looking at the North-East passage/curtain/screen corner
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('crosshair').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            window.camera.position.set(0.19, 1.45, 0.20);
            window.camera.lookAt(1.40, 1.62, 2.25);
        """)
        time.sleep(1)
        save_all("verify_curtain_screen_matched.png")

        # 2. Same perspective with radar minimap & metrics enabled
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
        """)
        time.sleep(1)
        save_all("verify_curtain_screen_radar.png")

        # 3. Close-up on station clock and passage pleated curtain
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            window.camera.position.set(0.95, 1.68, 0.35);
            window.camera.lookAt(1.68, 1.90, 1.15);
        """)
        time.sleep(1)
        save_all("verify_station_clock_detail.png")

        # 4. Close-up on fretwork screen, plush monkey toy, and coastal mural
        driver.execute_script("""
            window.camera.position.set(0.35, 1.60, 1.35);
            window.camera.lookAt(1.25, 1.80, 2.45);
        """)
        time.sleep(1)
        save_all("verify_screen_monkey_detail.png")

        # 5. Close-up on breakfast counter & Tuscan mural beside screen
        driver.execute_script("""
            window.camera.position.set(-0.25, 1.35, 1.20);
            window.camera.lookAt(0.30, 1.40, 2.45);
        """)
        time.sleep(1)
        save_all("verify_breakfast_nook_detail.png")

        # 6. Perspective matching user sofa photo media_1793257552222_7273887a.png
        # Facing sofa from front-right of coffee table looking West
        driver.execute_script("""
            window.camera.position.set(0.15, 1.25, -0.45);
            window.camera.lookAt(-1.60, 0.55, -0.45);
        """)
        time.sleep(1)
        save_all("verify_sofa_photo_matched.png")

        # 7. Top-down view showing whole room layout with updated radar minimap
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
            window.setViewMode('top');
        """)
        time.sleep(1)
        save_all("verify_minimap_top_view.png")

        print("All verification screenshots captured successfully!")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
