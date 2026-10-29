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

        # 1. Perspective matching user's reference photo media_1793257552222_7273887a.png
        # Showing 4 backrest bays, 4 circular mandala medallions, 4 horizontal striped pillows,
        # South chaise projecting forward, and coffee table in L-nook
        driver.execute_script("""
            window.camera.position.set(0.10, 1.30, -0.45);
            window.camera.lookAt(-1.35, 0.65, -0.45);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_sofa_photo_matched.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_sofa_photo_matched.png"))
        print("Captured verify_sofa_photo_matched.png")

        # 2. Closer view showing the 4 lumbar pillows and 4 medallions
        driver.execute_script("""
            window.camera.position.set(-0.40, 1.15, -0.15);
            window.camera.lookAt(-1.45, 0.65, -0.65);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_sofa_4pillows_detail.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_sofa_4pillows_detail.png"))
        print("Captured verify_sofa_4pillows_detail.png")

        # 3. View from South looking along the chaise and coffee table
        driver.execute_script("""
            window.camera.position.set(-0.40, 1.20, -1.80);
            window.camera.lookAt(-1.25, 0.60, -0.30);
        """)
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_sofa_chaise_perspective.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_sofa_chaise_perspective.png"))
        print("Captured verify_sofa_chaise_perspective.png")

        # 4. Top-down view showing the updated 2D minimap
        driver.execute_script("window.setViewMode('top');")
        time.sleep(1)
        driver.save_screenshot(os.path.join(art_dir, "verify_minimap_sofa_matched.png"))
        driver.save_screenshot(os.path.join(rep_dir, "verify_minimap_sofa_matched.png"))
        print("Captured verify_minimap_sofa_matched.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
