import undetected_chromedriver as uc
options = uc.ChromeOptions()
options.add_argument("--headless=new")
try:
    driver = uc.Chrome(options=options)
    print("Started without version_main!")
    driver.get("https://google.com")
    driver.quit()
except Exception as e:
    print(f"Error: {e}")
