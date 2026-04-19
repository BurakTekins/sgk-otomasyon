import time
import random
import os
import glob
import logging
from typing import Literal

_logger = logging.getLogger("sgk_otomasyon")

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from src import captcha
from src.config import DOWNLOAD_DIR, CHROMIUM_EXECUTABLE

# --- ANALİZDEN GELEN KESİN SEÇİCİLER ---
SEL_USER_PART1 = (By.ID, "kullaniciIlkKontrollerGiris_username")
SEL_USER_PART2 = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_kod")
SEL_SYS_PASS   = (By.ID, "kullaniciIlkKontrollerGiris_password")
SEL_WORK_PASS  = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_sifre")
SEL_CAPTCHA_IN = (By.ID, "kullaniciIlkKontrollerGiris_isyeri_guvenlik")
SEL_CAPTCHA_IMG= (By.ID, "guvenlik_kod")
SEL_CAPTCHA_REFRESH = (By.ID, "reload")
# Buton için kurşun geçirmez XPATH
SEL_SUBMIT_BTN = (By.XPATH, "//*[contains(text(), 'Giriş Yap')] | //input[@value='Giriş Yap']")

SEL_DROPDOWN_START = (By.ID, "tahakkukonaylanmisTahakkukDonemSecildi_hizmet_yil_ay_index")
SEL_DROPDOWN_END   = (By.ID, "tahakkukonaylanmisTahakkukDonemSecildi_hizmet_yil_ay_index_bitis")

def init_driver(headless: bool, download_dir: str = DOWNLOAD_DIR) -> uc.Chrome:
    """Tarayıcıyı başlatır ve indirme ayarlarını yapar."""
    abs_download_dir = os.path.abspath(download_dir)
    options = uc.ChromeOptions()
    
    # Portable Chromium varsa onu kullan
    if CHROMIUM_EXECUTABLE:
        options.binary_location = CHROMIUM_EXECUTABLE
        
    options.add_argument("--disable-popup-blocking")
    prefs = {
        "download.default_directory": abs_download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": False,
        "safebrowsing.disable_download_protection": True,
        "plugins.always_open_pdf_externally": True,
        "profile.default_content_setting_values.automatic_downloads": 1,
        "profile.default_content_setting_values.popups": 1,
    }
    options.add_experimental_option("prefs", prefs)
    
    if headless:
        options.add_argument("--headless=new")
        # Headless mod için gereksiz javascript evaluate hatalarını engelleyici ek argümanlar
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")

    # Chrome sürümünü sabitlemiyoruz, müşterinin güncel Chrome'una göre driver'ı otomatik indirsin
    # VEYA yanındaki portable Chromium'u kullansın
    driver = uc.Chrome(
        options=options, 
        headless=False,
        version_main=147,
        browser_executable_path=CHROMIUM_EXECUTABLE if CHROMIUM_EXECUTABLE else None
    )

    try:
        driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": abs_download_dir
        })  
    except Exception as e:
        pass

    return driver

def _check_and_solve_waf(driver: uc.Chrome) -> bool:
    """SGK'nın fırlattığı WAF (Anti-Bot) ekranını veya beklenmedik sayfaları kontrol eder."""
    source = driver.page_source.lower()
    if "human visitor" not in source and "support id" not in source:
        return False
        
    # Eğer WAF varsa sistemi kilitletmek yerine doğrudan hata fırlat!
    raise Exception("WAF Hatası: SGK Anti-Bot duvarı tespit edildi.")

def login(driver: uc.Chrome, username_part1: str, username_part2: str, system_password: str, workplace_password: str, is_captcha_retry: bool = False) -> Literal["success", "captcha_fail", "site_error", "unknown_error", "waf_error"]:
    try:
        if not is_captcha_retry:
            driver.get("https://ebildirge.sgk.gov.tr/EBildirgeV2")
            time.sleep(1)
            
            # Sayfa ilk açıldığında WAF çıktı mı?
            _check_and_solve_waf(driver)
        else:
            # Captcha hatası sonrası sayfayı yenilemiyoruz, sadece captcha'yı yeniliyoruz.
            try:
                refresh_btn = driver.find_element(*SEL_CAPTCHA_REFRESH)
                driver.execute_script("arguments[0].click();", refresh_btn)
                time.sleep(1)
            except Exception:
                pass

        wait = WebDriverWait(driver, 5)
        
        # Kullanıcı bilgilerini sadece ilk denemede giriyoruz.
        if not is_captcha_retry:
            u1_elem = wait.until(EC.presence_of_element_located(SEL_USER_PART1))
            u1_elem.clear()
            u1_elem.send_keys(str(username_part1))
            
            u2_elem = driver.find_element(*SEL_USER_PART2)
            u2_elem.clear()
            u2_elem.send_keys(str(username_part2))
        
        # Şifreleri her denemede tekrar giriyoruz
        sys_pass_elem = wait.until(EC.presence_of_element_located(SEL_SYS_PASS))
        sys_pass_elem.clear()
        sys_pass_elem.send_keys(str(system_password))
        
        work_pass_elem = driver.find_element(*SEL_WORK_PASS)
        work_pass_elem.clear()
        work_pass_elem.send_keys(str(workplace_password))

        # Ana Captcha'yı yakala, çöz ve doldur
        captcha_img = driver.find_element(*SEL_CAPTCHA_IMG)
        sol = captcha.solve(captcha_img.screenshot_as_base64)
        if not sol:
            return "captcha_fail"

        # Captcha cevabını aldıktan sonra belirtildiği gibi 1 saniye bekletiyoruz
        time.sleep(1)

        cap_in_elem = driver.find_element(*SEL_CAPTCHA_IN)
        cap_in_elem.clear()
        cap_in_elem.send_keys(sol)

        # Headless modunda yeni sekmelerin patlamasını engellemek ve Popup Blocker uyarısını aşmak için mevcut sekmede açılmaya zorluyoruz
        try:
            driver.execute_script("""
                window.open = function(url, name, specs) {
                    return {
                        closed: false,
                        outerWidth: 1024,
                        outerHeight: 768,
                        focus: function() {},
                        close: function() {}
                    };
                };
                Array.from(document.forms).forEach(f => f.target = '_self');
            """)
        except Exception:
            pass

        # Hızlıca Giriş Yap Butonuna tıkla
        submit_btn = driver.find_element(*SEL_SUBMIT_BTN)
        driver.execute_script("arguments[0].click();", submit_btn)
        
        # Sayfa tepkisi veya Javascript Alert (uyarı) pencereleri için kısa bir bekleme
        time.sleep(2)
        
        # Giriş Yap butonuna bastıktan sonra karşımıza Anti-Bot WAF (Human Visitor) ekranı da çıkabilir
        # Bu durumda hemen onu çözüp ilerlemesini sağlamalıyız
        _check_and_solve_waf(driver)
        
        # SGK sistemi "Güvenlik Kodunu Hatalı Girdiniz!" gibi hataları bazen popup (alert) olarak verir.
        try:
            alert = WebDriverWait(driver, 1).until(EC.alert_is_present())
            alert_text = alert.text.lower()
            alert.accept() # Alert'i kapat
            if "güvenlik" in alert_text or "kod" in alert_text or "captcha" in alert_text:
                return "captcha_fail"
            elif "hata" in alert_text or "yanlış" in alert_text or "şifre" in alert_text:
                return "site_error"
        except:
            pass # Herhangi bir alert yoksa problem yok, kaynağa bakmaya geç.
        
        # Sitenin yüklenmesini hesaba katarak en kritik kelimeleri bekliyoruz
        # (Yavaş internette 1.5 saniye yetmezse eski sayfayı okuyup yanlış karar almasın diye)
        time.sleep(2) 
        
        final_source = driver.page_source.lower()
        
        _logger.info(f"🤖 Modelin Tahmini: {sol}") # Çözdüğü kodu log basalım
        
        # ÖNCELİKLE HATA KONTROLLERİ YAPILMALI
        if "güvenlik anahtarı hatalıdır" in final_source or "güvenlik kodunu hatalı" in final_source:
            return "captcha_fail"
        
        if "hatalı" in final_source or "yanlış" in final_source or "bulunamadı" in final_source or "sistemde hata" in final_source:
            return "site_error"

        # BAŞARI KONTROLLERİ (Sayfada kesinlikle bu metinler olmalı)
        if any(x in final_source for x in ["hoşgeldiniz", "çıkış", "işyeri bilgileri", "anasayfa", "onaylanmış belgeler", "tahakkuk"]):
            return "success"
            
        # Eğer sayfa yüklenmediyse ve eski sayfada takılı kaldıysa form düğmesini arayıp anlayabiliriz
        if "id=\"kullaniciilkkontrollergiris_isyeri_sifre\"" in final_source:
             _logger.warning("⚠️ Hata verilmedi ama giriş sayfasına geri atıldı.")
             return "captcha_fail"

        return "success"

    except Exception as e:
        _logger.error(f"❌ Login Hatası: {e}")
        if "WAF" in str(e):
            return "waf_error"
        return "unknown_error"

def download_documents(driver: uc.Chrome, period: str, logger: logging.Logger, username_display: str, download_dir: str = DOWNLOAD_DIR) -> Literal["success", "no_data", "error"]:
    """
    Login sonrası Onaylanmış Belgeler'e gidip dönem seçer,
    her satır için TD ve SHD dosyalarını indirir.
    İndirmeleri klasör içerisindeki yeni dosyaları bekleyerek teyit eder.
    period format: "2026-02" → dropdown value "2026/02"
    """
    try:
        wait = WebDriverWait(driver, 15)

        # Onaylanmış Belgeler linkine tıkla
        logger.info(f"[{username_display}] Onaylanmış Belgeler sekmesine giriliyor...")
        onay_link = wait.until(EC.element_to_be_clickable(
            (By.PARTIAL_LINK_TEXT, "Onaylanmış Belgeler")
        ))
        onay_link.click()
        time.sleep(random.uniform(2.0, 3.5))

        # Frontend'den gelen periyot (örn: 2026-02) için 1 ay öncesi hesaplanıyor
        year, month = map(int, period.split('-'))
        month -= 1
        if month <= 0:
            month += 12
            year -= 1
        period_value = f"{year}/{month:02d}"

        # Başlangıç dropdown
        start_select = Select(wait.until(EC.presence_of_element_located(SEL_DROPDOWN_START)))
        try:
            start_select.select_by_value(period_value)
        except Exception:
            start_select.select_by_visible_text(period_value)
        time.sleep(random.uniform(0.5, 1.0))

        # Bitiş dropdown
        end_select = Select(driver.find_element(*SEL_DROPDOWN_END))
        try:
            end_select.select_by_value(period_value)
        except Exception:
            end_select.select_by_visible_text(period_value)
        time.sleep(random.uniform(0.5, 1.0))

        # Bilgileri Getir
        logger.info(f"[{username_display}] '{period}' Dönemi sorgulanıyor...")
        bilgi_btn = driver.find_element(By.CSS_SELECTOR, "input[type='submit'], button[type='submit']")
        bilgi_btn.click()
        time.sleep(random.uniform(2.5, 4.0))

        if "islem(" not in driver.page_source:
            logger.warning(f"[{username_display}] Herhangi bir tahakkuk tablosu bulunamadı.")
            return "no_data"

        # Aracı işyeri dropdown kontrolü
        araci_select_by_id = "tahakkukonaylanmisTahakkukDonemSecildi_isyeri_internetGosterimAraciNo"
        araci_options_data = []
        try:
            araci_selects = driver.find_elements(By.ID, araci_select_by_id)
            if araci_selects:
                options = araci_selects[0].find_elements(By.TAG_NAME, "option")
                araci_options_data = [(opt.get_attribute("value"), opt.text) for opt in options if opt.get_attribute("value") is not None]
        except Exception:
            pass

        if not araci_options_data:
            araci_options_data = [(None, "Varsayılan / Tek İşyeri")]
        else:
            logger.info(f"[{username_display}] {len(araci_options_data)} adet Aracı İşyeri bulundu. Sırayla indirilecek...")

        for val, text in araci_options_data:
            if val is not None:
                logger.info(f"[{username_display}] Aracı İşyeri seçiliyor: {text}")
                try:
                    araci_selects = driver.find_elements(By.ID, araci_select_by_id)
                    if araci_selects:
                        sel = Select(araci_selects[0])
                        sel.select_by_value(val)
                        driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", araci_selects[0])
                        time.sleep(4)
                        
                        # dropdown'ı tetikledikten sonra belki de tekrar 'Getir'/'Bul' butonuna basmak gerekebilir
                        bilgi_btn = driver.find_element(By.CSS_SELECTOR, "input[type='submit'], button[type='submit']")
                        if bilgi_btn:
                            driver.execute_script("arguments[0].click();", bilgi_btn)
                            time.sleep(3)
                except Exception as e:
                    logger.warning(f"[{username_display}] Aracı işyeri seçilemedi ({text}): {e}")

            # TD ve SHD linklerini bul (Şu anki tablo üzerinden)
            all_links = driver.find_elements(By.XPATH, "//a[@onclick]")
            td_links  = [l for l in all_links if "'TD'" in (l.get_attribute("onclick") or "")]
            shd_links = [l for l in all_links if "'SHD'" in (l.get_attribute("onclick") or "")]
            
            total_files = len(td_links) + len(shd_links)
            if total_files == 0:
                logger.warning(f"[{username_display}] {text} için TD veya SHD indirme bağlantısı mevcut değil.")
                continue
                
            logger.info(f"[{username_display}] {text} için Toplam {total_files} belge bulundu. İndirme başlıyor...")

            # İndirme Kontrol ve Tekrar Döngüsü İçin Yardımcı Fonksiyon
            def try_download_safely(link_elem, doc_type, current_idx) -> bool:
                for attempt in range(1, 4): # Maksimum 3 kere aynı yıldıza tıklamayı dener
                    # 1. Hamle: Mevcut PDF ve İndirilen (Temp) dosya sayımlarını al
                    old_pdfs = len(glob.glob(os.path.join(download_dir, "*.pdf")))
                    
                    try:
                        driver.execute_script("arguments[0].click();", link_elem)
                        logger.info(f"  -> [{doc_type}] ({current_idx}/{total_files}) Butonuna Tıklandı. Bekleniyor... (Deneme: {attempt}/3)")
                    except Exception as e:
                        logger.error(f"  -> Tıklanamadı! Hata: {e}")
                    
                    timeout = 30 # İndirme için max 30 saniye verilir
                    start_t = time.time()
                    is_downloaded = False
                    
                    while time.time() - start_t < timeout:
                        current_pdfs = len(glob.glob(os.path.join(download_dir, "*.pdf")))
                        crdownloads = glob.glob(os.path.join(download_dir, "*.crdownload*"))
                        
                        if current_pdfs > old_pdfs and len(crdownloads) == 0:
                            is_downloaded = True
                            break
                        
                        time.sleep(1)
                    
                    if is_downloaded:
                        logger.info(f"  [+] BAŞARILI: {doc_type} başarıyla kaydedildi!")
                        time.sleep(random.uniform(1.0, 2.0))
                        return True
                    else:
                        logger.warning(f"  [!] BAŞARISIZ: Klasörde dosya görünmedi! İşlem tekrar deneniyor...")
                        time.sleep(2)
                
                logger.error(f"  [X] KRİTİK HATA: {doc_type} belgesi 3 kere tıklama denenmesine rağmen indirilemedi!")
                return False

            # Linkleri Sırayla İndir
            current_idx = 1
            for link in td_links:
                success = try_download_safely(link, "TD Belgesi", current_idx)
                if not success:
                    return "error"
                current_idx += 1

            for link in shd_links:
                success = try_download_safely(link, "SHD Belgesi", current_idx)
                if not success:
                    return "error"
                current_idx += 1

            logger.info(f"[{username_display}] {text} İçin Tüm ({total_files}) Belgeler Eksiksiz İndirildi!")

        return "success"
    except TimeoutException:
        _logger.error("Zaman aşımı hatası.")
        return "error"
    except Exception as e:
        _logger.error(f"Beklenmedik bir hata oluştu: {e}")
        return "error"
