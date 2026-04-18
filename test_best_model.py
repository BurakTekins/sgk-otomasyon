import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import src.config
from src import browser_isveren as browser
from src import captcha

def run_test():
    print(f"👉 Kullanılacak Model Klasörü: {src.config.MODEL_DIR}")
    print("👉 Tarayıcı (Görünür halde) başlatılıyor...")
    
    drv = None
    try:
        drv = browser.init_driver(headless=False)
        drv.get("https://uyg.sgk.gov.tr/IsverenSistemi")
        time.sleep(2)
        
        try:
            browser._check_and_solve_waf(drv)
        except Exception as e:
            print(f"❌ SGK Kapalı veya WAF Engeline takıldı: {e}")
            return
            
        print("👉 Sayfa yüklendi, Captcha bekleniyor...")
        wait = WebDriverWait(drv, 10)
        captcha_img = wait.until(EC.presence_of_element_located((By.ID, "guvenlik_kod")))
        b64 = captcha_img.screenshot_as_base64
        print("👉 Captcha resmi alındı, model yüklenip çalıştırılıyor...")
        
        t0 = time.time()
        cozum = captcha.solve(b64)
        t1 = time.time()
        
        print("\n" + "="*40)
        print(f"�� YAPAY ZEKA TAHMİNİ : '{cozum}'")
        print(f"⏱️  ÇÖZÜLME SÜRESİ    : {t1 - t0:.2f} saniye")
        print("="*40 + "\n")
        time.sleep(3)
        
    finally:
        if drv:
            drv.quit()
        print("👉 Test bitti. Tarayıcı kapatıldı.")

if __name__ == "__main__":
    run_test()
