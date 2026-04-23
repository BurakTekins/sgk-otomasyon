import time
import random
import os
import glob
import logging
import shutil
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
    os.makedirs(download_dir, exist_ok=True)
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
    """SGK'nın aşırı sorgularda fırlattığı WAF (Anti-Bot) ekranını kontrol eder."""
    source = driver.page_source.lower()
    if "human visitor" not in source and "support id" not in source:
        return False
        
    raise Exception("WAF Hatası: SGK Anti-Bot duvarı tespit edildi.")

def login(driver: uc.Chrome, username_part1: str, username_part2: str, system_password: str, workplace_password: str, is_captcha_retry: bool = False) -> Literal["success", "captcha_fail", "site_error", "unknown_error", "waf_error", "browser_crash"]:
    
    # Captcha kayıt mekanizması için context değişkenleri
    captcha_data = {"img_path": None, "csv_path": None, "img_name": None, "sol": None}
    from src.config import BASE_DIR
    import base64
    
    def _finish(res_val):
        # Eger captcha çözülüp dosyaya kaydedilmişse:
        if captcha_data["img_path"] and os.path.exists(captcha_data["img_path"]):
            if res_val == "success":
                os.remove(captcha_data["img_path"])
            else:
                with open(captcha_data["csv_path"], "a", encoding="utf-8") as f:
                    f.write(f"{captcha_data['img_name']},{captcha_data['sol']}\n")
        return res_val

    try:
        # Eğer görünmeyen başka bir sekme kaldıysa ilk sekmeye geri dön
        if len(driver.window_handles) > 0:
            driver.switch_to.window(driver.window_handles[0])

        if not is_captcha_retry:
            driver.get("https://uyg.sgk.gov.tr/IsverenSistemi")
            time.sleep(2)
            _check_and_solve_waf(driver)
        else:
            # Captcha hatası sonrası sayfayı yenilemiyoruz, sadece captcha'yı yeniliyoruz.
            try:
                alert = driver.switch_to.alert
                alert.dismiss()
            except Exception:
                pass
            try:
                refresh_btn = driver.find_element(*SEL_CAPTCHA_REFRESH)
                driver.execute_script("arguments[0].click();", refresh_btn)
                time.sleep(1)
            except Exception:
                pass

        wait = WebDriverWait(driver, 5)
        
        # İşveren sisteminde Captcha hatası sonrası tüm kutular temizlendiği için
        # her denemede tüm bilgileri tekrar giriyoruz.
        if not is_captcha_retry:
            u1_elem = wait.until(EC.presence_of_element_located(SEL_USER_PART1))
            u1_elem.clear()
            u1_elem.send_keys(str(username_part1))
            
            u2_elem = driver.find_element(*SEL_USER_PART2)
            u2_elem.clear()
            u2_elem.send_keys(str(username_part2))
        
        sys_pass_elem = wait.until(EC.presence_of_element_located(SEL_SYS_PASS))
        sys_pass_elem.clear()
        sys_pass_elem.send_keys(str(system_password))
        
        work_pass_elem = driver.find_element(*SEL_WORK_PASS)
        work_pass_elem.clear()
        work_pass_elem.send_keys(str(workplace_password))

        # Ana Captcha'yı yakala, çöz ve doldur
        captcha_img = driver.find_element(*SEL_CAPTCHA_IMG)
        b64_img = captcha_img.screenshot_as_base64
        sol = captcha.solve(b64_img)
        
        # --- CAPTCHA KAYIT (TRAINING) MEKANİZMASI BAŞLANGICI ---
        failed_dir = os.path.join(BASE_DIR, "failed_captchas")
        os.makedirs(failed_dir, exist_ok=True)
        csv_path = os.path.join(failed_dir, "labels.csv")
        if not os.path.exists(csv_path):
            with open(csv_path, "w", encoding="utf-8") as f:
                f.write("filename,prediction\n")
                
        img_name = f"captcha_{int(time.time()*1000)}.png"
        img_path = os.path.join(failed_dir, img_name)
        
        if sol:
            with open(img_path, "wb") as fh:
                fh.write(base64.b64decode(b64_img))
            captcha_data["img_path"] = img_path
            captcha_data["csv_path"] = csv_path
            captcha_data["img_name"] = img_name
            captcha_data["sol"] = sol
        # --- CAPTCHA KAYIT (TRAINING) MEKANİZMASI SONU ---

        if not sol:
            return _finish("captcha_fail")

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
                return _finish("captcha_fail")
            elif "hata" in alert_text or "yanlış" in alert_text or "şifre" in alert_text:
                return _finish("site_error")
        except:
            pass # Herhangi bir alert yoksa problem yok, kaynağa bakmaya geç.
        
        # Sitenin yüklenmesini hesaba katarak en kritik kelimeleri bekliyoruz
        # (Yavaş internette 1.5 saniye yetmezse eski sayfayı okuyup yanlış karar almasın diye)
        time.sleep(2) 
        
        final_source = driver.page_source.lower()
        
        _logger.info(f"🤖 Modelin Tahmini: {sol}") # Çözdüğü kodu log basalım
        
        # ÖNCELİKLE HATA KONTROLLERİ YAPILMALI
        if "güvenlik anahtarı hatalıdır" in final_source or "güvenlik kodunu hatalı" in final_source:
            return _finish("captcha_fail")
        
        if "hatalı" in final_source or "yanlış" in final_source or "bulunamadı" in final_source or "sistemde hata" in final_source:
            return _finish("site_error")

        # BAŞARI KONTROLLERİ (Sayfada kesinlikle bu metinler olmalı)
        if any(x in final_source for x in ["hoşgeldiniz", "çıkış", "işyeri bilgileri", "anasayfa", "onaylanmış belgeler", "tahakkuk"]):
            return _finish("success")
            
        # Eğer sayfa yüklenmediyse ve eski sayfada takılı kaldıysa form düğmesini arayıp anlayabiliriz
        if "id=\"kullaniciilkkontrollergiris_isyeri_sifre\"" in final_source:
             _logger.warning("⚠️ Hata verilmedi ama giriş sayfasına geri atıldı.")
             return _finish("captcha_fail")

        return _finish("success")

    except Exception as e:
        _logger.error(f"❌ Login Hatası: {e}")
        if "WAF" in str(e):
            return "waf_error"
        if "no such window" in str(e) or "web view not found" in str(e) or "target window already closed" in str(e):
            return "browser_crash"
        return "unknown_error"

def wait_for_ajax_and_load(driver: uc.Chrome, timeout=10):
    """Sayfadaki Javascript ve AJAX işlemlerinin tamamen bitmesini saniyelik bekler."""
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    # SGK özelinde jQuery varsa onun bitmesini de bekle
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return (typeof jQuery != 'undefined') ? jQuery.active == 0 : true")
        )
    except Exception:
        pass

def download_documents(driver: uc.Chrome, period: str, logger: logging.Logger, username_display: str, download_dir: str = DOWNLOAD_DIR) -> Literal["success", "no_data", "error", "pdf_icerik_uyumsuz"]:
    """
    [İŞVEREN SİSTEMİ VERSİYONU]
    Login sonrası hedeflenen yere gider ve belgeleri indirir.
    (Burası kullanıcının direktifine göre yeniden yazılacaktır)
    """
    asgari_hata_var = False
    try:
        def wait_for_new_pdf(old_count: int, timeout: int = 30) -> bool:
            start_time = time.time()
            while time.time() - start_time < timeout:
                pdfs = glob.glob(os.path.join(download_dir, "*.pdf"))
                crdownloads = glob.glob(os.path.join(download_dir, "*.crdownload*"))
                if len(pdfs) > old_count and len(crdownloads) == 0:
                    time.sleep(1) # Dosyanın diske tam yazıldığından emin olmak için küçük pay
                    return True
                time.sleep(1)
            return False

        # Frontend'den gelen periyot (örn: 2026-02) için 2 ay öncesi hesaplanıyor
        year, month = map(int, period.split('-'))
        month -= 2
        if month <= 0:
            month += 12
            year -= 1
        period_value = f"{year}/{month:02d}"

        logger.info(f"[{username_display}] İşveren sistemi iç indirme mantığı aktif. Hedef Dönem (2 ay öncesi): {period_value}")
        time.sleep(2)
        
        # 1. Pop-up penceresine geçiş (SGK yeni sekmede açar)
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
            try:
                driver.maximize_window()
            except Exception:
                pass
        else:
            logger.info(f"[{username_display}] Tek sekme bulundu.")

        wait = WebDriverWait(driver, 10)

        # 2. İŞVEREN menüsüne tıkla
        logger.info(f"[{username_display}] İşveren menüsüne tıklanıyor...")
        isveren_menu = wait.until(EC.presence_of_element_located((By.XPATH, "//a[@href='#' and normalize-space()='İŞVEREN']")))
        driver.execute_script("arguments[0].click();", isveren_menu)
        time.sleep(2)

        # 3. MÜFREDAT KARTI linkine tıkla
        logger.info(f"[{username_display}] Müfredat Kartı alt menüsüne tıklanıyor...")
        mufredat_menu = wait.until(EC.presence_of_element_located((By.ID, "menuForm:anaMenu1subItem0")))
        driver.execute_script("arguments[0].click();", mufredat_menu)
        time.sleep(3)

        # --- AŞAMA 1: 6661 Asgari Destek İndirme ---
        logger.info(f"[{username_display}] 6661 Asgari Destek işlemleri başlatılıyor...")
        wait_for_ajax_and_load(driver, timeout=10)

        # --- KRİTİK IFRAME KONTROLÜ ---
        try:
            driver.switch_to.default_content()
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if len(iframes) > 0:
                driver.switch_to.frame(iframes[0])
                logger.info(f"[{username_display}] Sayfa bir IFrame (Çerçeve) kullanıyor. İlgili çerçeveye geçiş yapıldı.")
        except Exception:
            pass

        try:
            secim_elem = wait.until(EC.presence_of_element_located((By.ID, "secim")))
            Select(secim_elem).select_by_value("3")
            # Garantilemek için JS ile de tetikliyoruz:
            driver.execute_script("arguments[0].value = '3'; arguments[0].dispatchEvent(new Event('change'));", secim_elem)
            wait_for_ajax_and_load(driver, timeout=5)

            # Asgari Destek yılı için hedef yılı bul ve 'sec' ID'li dropdown'dan seç
            try:
                sec_dropdown = wait.until(EC.presence_of_element_located((By.ID, "sec")))
                sec_select = Select(sec_dropdown)
                target_year_str = str(year)
                try:
                    sec_select.select_by_visible_text(target_year_str)
                    driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", sec_dropdown)
                    logger.info(f"[{username_display}] Asgari Destek için hedef yıl ({target_year_str}) başarıyla seçildi.")
                    time.sleep(2)
                except Exception as ex_year:
                    logger.warning(f"[{username_display}] Yıl ({target_year_str}) dropdown'da bulunamadı, varsayılan yılda kalındı. {str(ex_year)[:50]}")
            except Exception as e_sec:
                logger.info(f"[{username_display}] Asgari destek yılı ('sec' dropdown) bulunamadı, varsayılan yıl ile devam ediliyor.")

        except Exception as e:
            logger.error(f"[{username_display}] 'secim' dropdown yüklenemedi. Zaten Asgari Destek yoktur. Hata: {str(e)[:50]}")
            return "error"

        # Listele (secimBelirle_0) butonuna bas
        try:
            listele_btn = wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_0")))
            driver.execute_script("arguments[0].click();", listele_btn)
        except Exception:
            logger.error(f"[{username_display}] 'Listele' butonu (secimBelirle_0) bulunamadı!")
            return "error"
        
        logger.info(f"[{username_display}] Listele butonuna basıldı. PDF butonunun gelmesi (AJAX) bekleniyor...")
        wait_for_ajax_and_load(driver, timeout=15)
        time.sleep(1)

        # Pdf Döküm Al (asgariDestekHazirlaPdfOlustur_0) butonuna tıkla
        try:
            asgari_pdf_btn = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.ID, "asgariDestekHazirlaPdfOlustur_0")))
            logger.info(f"[{username_display}] 6661 Asgari Destek PDF belgesi indiriliyor...")
            
            old_pdf_count = len(glob.glob(os.path.join(download_dir, "*.pdf")))
            driver.execute_script("arguments[0].click();", asgari_pdf_btn)
            
            # --------- SIFIR HATA PDF İÇERİK KONTROLÜ (YIL VE AY TEYİDİ) BAŞLANGICI ---------
            if wait_for_new_pdf(old_pdf_count, timeout=30):
                logger.info(f"  [+] BAŞARILI: 6661 Asgari Destek başarıyla klasöre kaydedildi! İçerik doğrulaması başlatılıyor...")

                target_y_str = str(year)
                target_m_str = f"{month:02d}"
                logger.info(f"[{username_display}] PDF içinde kesin eşleşme aranıyor: Yıl={target_y_str}, Ay={target_m_str}")

                pdf_listesi = glob.glob(os.path.join(download_dir, "*.pdf"))
                asgari_pdfler = [f for f in pdf_listesi if "Asgari" in os.path.basename(f) or "asgari" in os.path.basename(f).lower()]
                
                if asgari_pdfler:
                    son_inen_pdf = max(asgari_pdfler, key=os.path.getmtime)
                    bulundu = False

                    try:
                        import pdfplumber
                        import re

                        with pdfplumber.open(son_inen_pdf) as pdf:
                            for page in pdf.pages:
                                # YÖNTEM 1: Yapısal Tablo Analizi
                                tables = page.extract_tables()
                                for table in tables:
                                    for row in table:
                                        row_clean = [str(cell).strip() for cell in row if cell is not None and str(cell).strip() != ""]
                                        # Yıl Index 1'de, Ay Index 2'de olmak zorunda. Tahsilat Tarihi (Index 5) okunmaz.
                                        if len(row_clean) >= 3:
                                            if row_clean[1] == target_y_str and row_clean[2] == target_m_str:
                                                bulundu = True
                                                break
                                    if bulundu: break
                                
                                # YÖNTEM 2: Emniyet Sibobu (Tablo okunamazsa satır başından Regex)
                                if not bulundu:
                                    text = page.extract_text()
                                    if text:
                                        # ^ işareti regex'te "satırın başlangıcı" demektir. 
                                        pattern = re.compile(rf"^\s*\d+\s+{target_y_str}\s+{target_m_str}\b")
                                        for line in text.split('\n'):
                                            if pattern.search(line):
                                                bulundu = True
                                                break
                                if bulundu: break

                        if not bulundu:
                            logger.warning(f"[{username_display}] ❌ DİKKAT: PDF'te {target_y_str}/{target_m_str} eşleşmedi! Dosya 'SUPHELI_PDFLER' klasörüne taşınıyor.")
                            supheli_dir = os.path.join(os.path.dirname(download_dir), "SUPHELI_PDFLER")
                            os.makedirs(supheli_dir, exist_ok=True)
                            yeni_ad = f"HATA_{target_y_str}_{target_m_str}_{os.path.basename(son_inen_pdf)}"
                            shutil.move(son_inen_pdf, os.path.join(supheli_dir, yeni_ad))
                            asgari_hata_var = True
                        else:
                            logger.info(f"[{username_display}] ✅ PDF İÇERİĞİ TEYİT EDİLDİ: {target_y_str}/{target_m_str} dönemi belgede mevcut.")

                    except ImportError:
                        logger.error(f"[{username_display}] KRİTİK EKSİK: 'pdfplumber' kurulu değil! İçerik doğrulanamadı.")
                        asgari_hata_var = True
                    except Exception as e:
                        logger.error(f"[{username_display}] PDF analiz edilemedi: {e}.")
                        asgari_hata_var = True
            else:
                logger.warning(f"[{username_display}] Asgari Destek PDF'i indirilemedi veya zaman aşımına uğradı!")
            # --------- SIFIR HATA PDF İÇERİK KONTROLÜ (YIL VE AY TEYİDİ) SONU ---------
                
        except Exception:
            logger.warning(f"[{username_display}] 'Pdf Döküm Al' butonu çıkmadı! Bu hesaba ait {period_value} döneminde asgari destek kaydı yok sayılıyor.")
        # Seçim Kutusu'nu tekrar 1 (Müfredat) olarak seç
        try:
            secim_elem = wait.until(EC.presence_of_element_located((By.ID, "secim")))
            Select(secim_elem).select_by_value("1")
            driver.execute_script("arguments[0].value = '1'; arguments[0].dispatchEvent(new Event('change'));", secim_elem)
            wait_for_ajax_and_load(driver, timeout=5)
        except Exception:
            pass

        logger.info(f"[{username_display}] Sayfaya ulaşıldı ve Aşama 1 tamamlandı. Aşama 2 (Müfredat) işlemleri başlıyor...")

        # --- AŞAMA 2: Müfredat PDF İndirme ---
        try:
            muf_secim_elem = wait.until(EC.presence_of_element_located((By.ID, "muf_secim")))
            Select(muf_secim_elem).select_by_value("1")
            driver.execute_script("arguments[0].value = '1'; arguments[0].dispatchEvent(new Event('change'));", muf_secim_elem)
            wait_for_ajax_and_load(driver, timeout=5)
            logger.info(f"[{username_display}] Seçim şekli 'Dönem' olarak değiştirildi.")
        except Exception as e:
            logger.error(f"[{username_display}] 'Seçim Şekli' (muf_secim) bulunamadı veya değiştirilemedi: {str(e)[:50]}")

        logger.info(f"[{username_display}] AŞAMA 2 TARİH SEÇİMİ VE İNDİRME İŞLEMLERİ BAŞLATILIYOR...")

        try:
            baslangic_kutu = wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bas")))
            bitis_kutu = wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bit")))
            
            Select(baslangic_kutu).select_by_visible_text(period_value)
            driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", baslangic_kutu)
            
            Select(bitis_kutu).select_by_visible_text(period_value)
            driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", bitis_kutu)
            
            logger.info(f"[{username_display}] İşlem Tarih Aralığı: Bitiş ve Başlangıç kutularına {period_value} başarıyla seçildi.")
            time.sleep(1)

        except Exception as e:
            logger.error(f"[{username_display}] Tarih girişi sırasında (Aşama 2) hata meydana geldi. İstenen tarih bulunamamış olabilir: {str(e)[:50]}")

        try:
            listele_btn = wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_0")))
            driver.execute_script("arguments[0].click();", listele_btn)
            logger.info(f"[{username_display}] 2. Listele butonuna basıldı. Müfredat Tablosu bekleniyor...")
            wait_for_ajax_and_load(driver, timeout=15)
            time.sleep(2)
        except Exception:
            logger.error(f"[{username_display}] Aşama 2: 'Listele' butonu (secimBelirle_0) bulunamadı!")
            return "error"

        try:
            mufredat_pdf_btn = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "secimBelirle_mufredatKartiPdf")))
            logger.info(f"[{username_display}] Müfredat Kartı PDF belgesi indiriliyor...")
            
            old_pdf_count = len(glob.glob(os.path.join(download_dir, "*.pdf")))
            driver.execute_script("arguments[0].click();", mufredat_pdf_btn)
            
            if wait_for_new_pdf(old_pdf_count, timeout=40):
                logger.info(f"  [+] BAŞARILI: Müfredat Kartı başarıyla klasöre kaydedildi!")
            else:
                logger.error(f"[{username_display}] Müfredat Kartı PDF'i indirilemedi veya zaman aşımına uğradı!")
                return "error"
                
        except Exception:
            logger.error(f"[{username_display}] 'Müfredat PDF Döküm Al' butonu çıkmadı! Kayıt olmayabilir.")
            return "error"

        logger.info(f"[{username_display}] İşveren sistemi üzerindeki iki evrağın indirme operasyonu tamamlandı.")

        # Açık kalan sekmeleri kapat, ilk sekmeye dön
        try:
            handles = driver.window_handles
            for handle in handles[1:]:
                driver.switch_to.window(handle)
                driver.close()
            driver.switch_to.window(driver.window_handles[0])
        except Exception:
            pass

        if asgari_hata_var:
            logger.warning(f"[{username_display}] İşlem bitti ama Asgari Destek sorunlu olduğu için hatalı sayılacak.")
            return "pdf_icerik_uyumsuz"

        return "success"
        
    except (TimeoutException, WebDriverException) as e:
        _logger.error(f"WebDriver exception during download: {e}")
        return "error"
    except Exception as e:
        _logger.error(f"Unexpected exception during download: {e}")
        return "error"