import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

def main():
    os.makedirs('reports/competition_verification', exist_ok=True)

    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--use-gl=angle')
    options.add_argument('--use-angle=swiftshader')
    options.add_argument('--window-size=1280,720')
    driver = webdriver.Chrome(options=options)
    try:
        driver.get('http://localhost:8080/viewer/model.html')
        time.sleep(3)

        # Ensure walk mode
        driver.execute_script("""
            window.setViewMode('walk');
            document.getElementById('walk-blocker').style.display = 'none';
        """)
        time.sleep(1)

        # 1. Entrance Door (matching User Screenshot 1)
        driver.execute_script("""
            window.camera.position.set(-0.70, 1.40, 1.575);
            window.camera.lookAt(-1.885, 1.30, 1.575);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_door_upgraded.png')
        print("Captured verify_door_upgraded.png")

        # 2. East Hallway Passage (matching User Screenshot 2)
        driver.execute_script("""
            window.camera.position.set(-0.20, 1.40, 0.70);
            window.camera.lookAt(2.20, 1.30, 1.40);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_passage_east.png')
        print("Captured verify_passage_east.png")

        # 3. Wider angle showing Room Divider, East Passage, and Breakfast Nook
        driver.execute_script("""
            window.camera.position.set(-0.50, 1.40, 0.20);
            window.camera.lookAt(1.50, 1.30, 1.40);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_passage_context.png')
        print("Captured verify_passage_context.png")

        # 4. Top-down Floorplan with Minimap Radar
        driver.execute_script("window.setViewMode('top');")
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_minimap_topdown.png')
        print("Captured verify_minimap_topdown.png")

    finally:
        driver.quit()

if __name__ == '__main__':
    main()
