import base64
import time
from typing import Literal

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from src.config import DOWNLOAD_DIR
from src import captcha

# --- GÜVENİLİR SEÇİCİLER (ID'ler) ---
SEL_USER_PART1 = (By.ID, "kullaniciIlkKontrollerGiris_username")
SEL_USER_PART2 = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_kod")
SEL_SYS_PASS   = (By.ID, "kullaniciIlkKontrollerGiris_password")
SEL_WORK_PASS  = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_sifre")
SEL_CAPTCHA_IN = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_guvenlik")
SEL_CAPTCHA_IMG= (By.ID, "guvenlik_kod")

def init_driver(headless: bool) -> webdriver.Chrome:
    """Returns a configured Chrome WebDriver with download directory set."""
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    
    prefs = {
        "download.default_directory": DOWNLOAD_DIR,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
    }
    options.add_experimental_option("prefs", prefs)
    
    # disable automation banner
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(options=options)
    return driver


def login(driver: webdriver.Chrome, username_part1: str, username_part2: str, system_password: str, workplace_password: str) -> Literal["success", "captcha_fail", "site_error", "unknown_error"]:
    """
    Login flow for EBildirgeV2.
    """
    try:
        driver.get("https://ebildirge.sgk.gov.tr/EBildirgeV2")
        
        # 1. Elementlerin yüklenmesini bekle (10 saniye zaman aşımı)
        wait = WebDriverWait(driver, 10)
        user_part1_elem = wait.until(EC.element_to_be_clickable(SEL_USER_PART1))
        
        # 2. Form alanlarını ID'lerine göre bul ve doldur
        user_part1_elem.clear()
        user_part1_elem.send_keys(str(username_part1))
        
        user_part2_elem = driver.find_element(*SEL_USER_PART2)
        user_part2_elem.clear()
        user_part2_elem.send_keys(str(username_part2))
        
        sys_pass_elem = driver.find_element(*SEL_SYS_PASS)
        sys_pass_elem.clear()
        sys_pass_elem.send_keys(str(system_password))
        
        work_pass_elem = driver.find_element(*SEL_WORK_PASS)
        work_pass_elem.clear()
        work_pass_elem.send_keys(str(workplace_password))
        
        # 3. CAPTCHA İşlemleri
        captcha_img = driver.find_element(*SEL_CAPTCHA_IMG)
        base64_image = captcha_img.screenshot_as_base64
        
        # Gemini vision API'ye gönder
        captcha_solution = captcha.solve(base64_image)
        
        # Güvenlik kodu alanını doldur
        if captcha_solution:
            captcha_input = driver.find_element(*SEL_CAPTCHA_IN)
            captcha_input.clear()
            captcha_input.send_keys(captcha_solution)
        
        # 4. Giriş Yap butonuna tıkla
        submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit'], button")
        submit_btn.click()
        
        # 5. Sonuç Tespiti
        time.sleep(3) # Sayfanın yeniden yüklenmesini / hatayı bekle
        
        page_source = driver.page_source.lower()
        
        if "güvenlik kodunu hatalı" in page_source or "captcha" in page_source:
             return "captcha_fail"
             
        if "hatalı" in page_source or "bulunamadı" in page_source or "invalid" in page_source or "yanlış" in page_source:
             return "site_error"
             
        if "sistemde hata" in page_source or "error" in page_source:
             return "site_error"

        # Check if login success 
        if "giriş yap" not in page_source and "EBildirgeV2" not in driver.current_url:
            return "success"
        elif "hoşgeldiniz" in page_source or "çıkış" in page_source:
            return "success"

        return "success"
        
    except (TimeoutException, WebDriverException) as e:
        print(f"WebDriver exception during login: {e}")
        return "unknown_error"
    except Exception as e:
        print(f"Unexpected exception during login: {e}")
        return "unknown_error"