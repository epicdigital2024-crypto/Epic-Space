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

        # 1. Look directly down the hallway corridor at the upgraded 3D architectural door
        # Camera in the hallway at X = 2.40, Y = 1.40, Z = 1.40 looking East at X = 3.225
        driver.execute_script("""
            window.setViewMode('walk');
            document.getElementById('walk-blocker').style.display = 'none';
            window.camera.position.set(2.20, 1.40, 1.40);
            window.camera.lookAt(3.225, 1.40, 1.40);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_corridor_door_aligned.png')
        print("Captured verify_corridor_door_aligned.png")

        # 2. Look from living room towards hallway entrance showing door through opening
        driver.execute_script("""
            window.camera.position.set(0.60, 1.40, 1.40);
            window.camera.lookAt(3.225, 1.35, 1.40);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_corridor_view_from_room.png')
        print("Captured verify_corridor_view_from_room.png")

        # 3. Look UP at the ceiling from room center (Y=1.40 looking up at Y=2.60)
        driver.execute_script("""
            window.camera.position.set(0.00, 1.40, -0.20);
            window.camera.lookAt(0.00, 2.60, -0.201);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_ceiling_clean_up.png')
        print("Captured verify_ceiling_clean_up.png")

        # 4. Angled view of ceiling showing soffit, cove light, downlights & fan
        driver.execute_script("""
            window.camera.position.set(-1.00, 1.40, -1.20);
            window.camera.lookAt(0.00, 2.55, 0.40);
        """)
        time.sleep(1)
        driver.save_screenshot('reports/competition_verification/verify_ceiling_cove_perspective.png')
        print("Captured verify_ceiling_cove_perspective.png")

    finally:
        driver.quit()

if __name__ == '__main__':
    main()
