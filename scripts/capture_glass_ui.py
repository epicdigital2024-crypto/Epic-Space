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
    options.add_argument("--window-size=1366,768")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get("http://localhost:8080/viewer/model.html")
        time.sleep(3)

        def save_all(fname):
            driver.save_screenshot(os.path.join(rep_dir, fname))
            for ad in art_dirs:
                driver.save_screenshot(os.path.join(ad, fname))
            print(f"Captured {fname}")

        # 1. Glass UI Overview with 3D model in background
        save_all("verify_glass_ui_overview.png")

        # 2. Glass UI Walkthrough card overlay
        driver.execute_script("""
            document.getElementById('walk-blocker').style.display = 'flex';
        """)
        time.sleep(1)
        save_all("verify_glass_ui_walkthrough_card.png")

        # 3. Glass UI SOP Specifications Modal
        driver.execute_script("""
            document.getElementById('walk-blocker').style.display = 'none';
            window.openSOPModal();
        """)
        time.sleep(1)
        save_all("verify_glass_ui_specs_modal.png")

        # 4. In Orbit Dollhouse Mode with Glass UI
        driver.execute_script("""
            window.closeSOPModal();
            window.setViewMode('model');
        """)
        time.sleep(2)
        save_all("verify_glass_ui_orbit_mode.png")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
