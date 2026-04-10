import undetected_chromedriver as uc
import time
options = uc.ChromeOptions()
options.add_argument('--headless')
driver = uc.Chrome(options=options, version_main=146)
driver.get("https://ebildirge.sgk.gov.tr/EBildirgeV2")
time.sleep(3)
with open("sgk_source.html", "w") as f:
    f.write(driver.page_source)
driver.quit()
