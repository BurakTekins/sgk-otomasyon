import undetected_chromedriver as uc
import time

try:
    options = uc.ChromeOptions()
    options.add_argument("--headless=new")
    
    # Try with version_main=147 since system chrome is 147
    driver = uc.Chrome(options=options, version_main=147)
    print("Browser started successfully!")
    driver.get("https://google.com")
    print(f"Page title: {driver.title}")
    driver.quit()
except Exception as e:
    print(f"Error: {e}")
