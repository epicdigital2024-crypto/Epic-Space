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
    options.add_argument("--use-gl=angle")
    options.add_argument("--use-angle=swiftshader")
    options.add_argument("--window-size=1280,720")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get("http://localhost:8080/viewer/model.html")
        time.sleep(3)

        def save_all(fname):
            driver.save_screenshot(os.path.join(rep_dir, fname))
            for ad in art_dirs:
                driver.save_screenshot(os.path.join(ad, fname))
            print(f"Captured {fname}")

        # 1. Perspective showing East wall: Sony TV console AND Breakfast Nook right beside it!
        driver.execute_script("""
            window.setViewMode('walk');
            document.getElementById('walk-blocker').style.display = 'none';
            document.getElementById('info-panel').style.display = 'none';
            document.getElementById('crosshair').style.display = 'none';
            document.getElementById('minimap-card').style.display = 'none';
            // Stand at West side looking East towards TV & Nook
            window.camera.position.set(0.00, 1.40, 0.40);
            window.camera.lookAt(1.85, 1.30, 1.20);
        """)
        time.sleep(1)
        save_all("verify_nook_beside_tv_perspective.png")

        # 2. View from the living room looking into the square breakfast alcove
        # Showing East wall table (beside TV), North wall coastal mural, and YZ screen with monkey
        driver.execute_script("""
            window.camera.position.set(0.40, 1.35, 0.50);
            window.camera.lookAt(1.35, 1.45, 2.30);
        """)
        time.sleep(1)
        save_all("verify_square_nook_beside_tv_matched.png")

        # 3. View showing TV console on East wall with breakfast nook right next to it
        driver.execute_script("""
            window.camera.position.set(-0.20, 1.30, -0.20);
            window.camera.lookAt(1.70, 1.30, 0.90);
        """)
        time.sleep(1)
        save_all("verify_tv_and_nook_side_by_side.png")

        # 4. View of the Kitchen showing that the kitchen doorway is now completely clean
        # with NO breakfast table in front of it!
        driver.execute_script("""
            window.camera.position.set(-0.20, 1.35, 1.20);
            window.camera.lookAt(-0.95, 1.35, 2.55);
        """)
        time.sleep(1)
        save_all("verify_kitchen_clean_no_nook.png")

        # 5. Top-down minimap view showing East wall nook beside TV
        driver.execute_script("""
            document.getElementById('info-panel').style.display = 'block';
            document.getElementById('minimap-card').style.display = 'block';
            window.setViewMode('top');
        """)
        time.sleep(1)
        save_all("verify_minimap_nook_beside_tv.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
