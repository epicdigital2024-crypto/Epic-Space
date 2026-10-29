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

        # 1. Perspective matching user photo media_1793259498571_55f50bf4.jpg
        # Completely unobstructed full photorealistic view (info panel hidden)
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('crosshair').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            window.camera.position.set(0.35, 1.38, 0.40);
            window.camera.lookAt(1.48, 1.48, 1.82);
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

        # 3. Close-up on station clock and curtain
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'none';
            window.camera.position.set(0.85, 1.68, 0.65);
            window.camera.lookAt(1.68, 1.82, 1.25);
        """)
        time.sleep(1)
        save_all("verify_station_clock_detail.png")

        # 4. Close-up on screen, plush monkey toy, and coastal mural
        driver.execute_script("""
            window.camera.position.set(0.40, 1.55, 1.15);
            window.camera.lookAt(1.30, 1.68, 2.05);
        """)
        time.sleep(1)
        save_all("verify_screen_monkey_detail.png")

        # 5. Top-down view
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
            window.setViewMode('top');
        """)
        time.sleep(1)
        save_all("verify_minimap_screen_updated.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
