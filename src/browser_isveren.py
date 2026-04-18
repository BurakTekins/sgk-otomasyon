import time
import random
import os
import glob
import logging
from typing import Literal

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from src import captcha
from src.config import DOWNLOAD_DIR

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
    options = uc.ChromeOptions()
    options.add_argument("--disable-popup-blocking")
    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
        "plugins.always_open_pdf_externally": True,
        "profile.default_content_setting_values.automatic_downloads": 1,
        "profile.default_content_setting_values.popups": 1,
    }
    options.add_experimental_option("prefs", prefs)
    driver = uc.Chrome(options=options, headless=headless, version_main=146)
    return driver

def _check_and_solve_waf(driver: uc.Chrome) -> bool:
    """SGK'nın aşırı sorgularda fırlattığı WAF (Anti-Bot) ekranını kontrol eder ve çözer."""
    source = driver.page_source.lower()
    if "human visitor" not in source and "support id" not in source:
        return False
        
    print("\n" + "!"*50)
    print("🛡️ SGK Anti-Bot (WAF) duvarı tespit edildi!")
    print("⚠️ DİKKAT: 'CHAMPION_V2' yapay zeka modelimiz SADECE yeşil renkli SGK şifrelerine")
    print("özel eğitilmiştir. Bu sayfadaki gri/siyah ve karmaşık formattaki resmi (DrBawP vb.)")
    print("hayatında hiç görmediği için sürekli 'C2C' gibi ezber kelimeler sallayacaktır.")
    print("👉 Lütfen açık olan tarayıcıdan WAF kodunu ELLE girip 'Submit' butonuna basın.")
    input("✅ Sayfa açıldıktan sonra buraya gelip ENTER tuşuna basın... ")
    print("!"*50 + "\n")
    return True

def login(driver: uc.Chrome, username_part1: str, username_part2: str, system_password: str, workplace_password: str, is_captcha_retry: bool = False) -> Literal["success", "captcha_fail", "site_error", "unknown_error", "waf_error"]:
    try:
        # Eğer görünmeyen başka bir sekme kaldıysa ilk sekmeye geri dön
        if len(driver.window_handles) > 0:
            driver.switch_to.window(driver.window_handles[0])

        if not is_captcha_retry:
            driver.get("https://uyg.sgk.gov.tr/IsverenSistemi")
            time.sleep(2)
            _check_and_solve_waf(driver)
        else:
            # Captcha retry durumunda genelde sayfa zaten açıktır, ama şifre kısımları vs doludur veya yenilenmiştir
            try:
                alert = driver.switch_to.alert
                alert.dismiss()
            except Exception:
                pass
            driver.refresh()
            time.sleep(1)

        wait = WebDriverWait(driver, 5)
        
        # İşveren sisteminde Captcha hatası sonrası tüm kutular temizlendiği için
        # her denemede tüm bilgileri tekrar giriyoruz.
        u1_elem = wait.until(EC.presence_of_element_located(SEL_USER_PART1))
        u1_elem.clear()
        u1_elem.send_keys(str(username_part1))
        
        u2_elem = driver.find_element(*SEL_USER_PART2)
        u2_elem.clear()
        u2_elem.send_keys(str(username_part2))
        
        sys_pass_elem = driver.find_element(*SEL_SYS_PASS)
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
        
        print(f"🤖 Modelin Tahmini: {sol}") # Çözdüğü kodu ekrana basalım
        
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
             print("⚠️ Hata verilmedi ama giriş sayfasına geri atıldı.")
             return "captcha_fail"

        return "success"

    except Exception as e:
        print(f"❌ Login Hatası: {e}")
        if "WAF" in str(e):
            return "waf_error"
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

def download_documents(driver: uc.Chrome, period: str, logger: logging.Logger, username_display: str, download_dir: str = DOWNLOAD_DIR) -> Literal["success", "no_data", "error"]:
    """
    [İŞVEREN SİSTEMİ VERSİYONU]
    Login sonrası hedeflenen yere gider ve belgeleri indirir.
    (Burası kullanıcının direktifine göre yeniden yazılacaktır)
    """
    try:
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
            driver.maximize_window()
        else:
            logger.info(f"[{username_display}] Tek sekme bulundu.")

        wait = WebDriverWait(driver, 10)

        # 2. İŞVEREN menüsüne tıkla
        logger.info(f"[{username_display}] İşveren menüsüne tıklanıyor...")
        # Tıklanabilirlik yerine doğrudan DOM'da var olmasını bekliyoruz
        isveren_menu = wait.until(EC.presence_of_element_located((By.XPATH, "//a[@href='#' and normalize-space()='İŞVEREN']")))
        
        # Olası mouse/koordinat kaymalarını veya başka bir elementin üstüne binmesini es geçmek için
        # SADECE Javascript ile tıklama yapıyoruz. Bu, animasyona takılmadan kesin hedef vurur.
        driver.execute_script("arguments[0].click();", isveren_menu)
        
        # Menünün aşağı doğru kayarak açılma animasyonunu kesin olarak bekle (Aksi halde altındaki menü kaçıyor)
        time.sleep(2)

        # 3. MÜFREDAT KARTI linkine tıkla
        logger.info(f"[{username_display}] Müfredat Kartı alt menüsüne tıklanıyor...")
        mufredat_menu = wait.until(EC.presence_of_element_located((By.ID, "menuForm:anaMenu1subItem0")))
        driver.execute_script("arguments[0].click();", mufredat_menu)
        
        # Sayfanın yüklenmesini bekle
        time.sleep(3)

        # --- AŞAMA 1: 6661 Asgari Destek İndirme ---
        logger.info(f"[{username_display}] 6661 Asgari Destek işlemleri başlatılıyor...")

        # Sayfanın / AJAX'ın hazır olmasını akıllıca bekle (Bulduğu an yarım saniyelik reaksiyonla geçer)
        wait_for_ajax_and_load(driver, timeout=10)

        # --- KRİTİK IFRAME KONTROLÜ ---
        # İşveren sistemindeki "Müfredat Kartı" aslında sayfanın içinde bir iframe olabilir.
        try:
            # Önce ana sayfaya dönelim (ne olur ne olmaz)
            driver.switch_to.default_content()
            # "anaKapsam" veya isimsiz bir iframe varsa ona odaklanmayı deneyelim
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if len(iframes) > 0:
                # Olası ana içeriği taşıyan iframe
                driver.switch_to.frame(iframes[0])
                logger.info(f"[{username_display}] Sayfa bir IFrame (Çerçeve) kullanıyor. İlgili çerçeveye geçiş yapıldı.")
        except Exception:
            pass

        try:
            secim_elem = wait.until(EC.presence_of_element_located((By.ID, "secim")))
            Select(secim_elem).select_by_value("3")
        except Exception as e:
            logger.error(f"[{username_display}] 'secim' dropdown yüklenemedi. Zaten Asgari Destek yoktur. Hata: {str(e)[:50]}")
            return "error"
        
        # Garantilemek için JS ile de tetikliyoruz:
        driver.execute_script("arguments[0].value = '3'; arguments[0].dispatchEvent(new Event('change'));", secim_elem)
        wait_for_ajax_and_load(driver, timeout=5)

        # Listele (secimBelirle_0) butonuna bas
        try:
            listele_btn = wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_0")))
            driver.execute_script("arguments[0].click();", listele_btn)
        except Exception:
            logger.error(f"[{username_display}] 'Listele' butonu (secimBelirle_0) bulunamadı!")
            return "error"
        
        logger.info(f"[{username_display}] Listele butonuna basıldı. PDF butonunun gelmesi (AJAX) bekleniyor...")
        wait_for_ajax_and_load(driver, timeout=15)
        # Ekstra tablo render payı
        time.sleep(1)

        # Pdf Döküm Al (asgariDestekHazirlaPdfOlustur_0) butonuna tıkla
        try:
            asgari_pdf_btn = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.ID, "asgariDestekHazirlaPdfOlustur_0")))
            logger.info(f"[{username_display}] 6661 Asgari Destek PDF belgesi indiriliyor...")
            driver.execute_script("arguments[0].click();", asgari_pdf_btn)
            time.sleep(4) # Ağ hızına göre indirme payı veriyoruz mecburen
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
        # Seçim Şekli'ni 1 (Dönem) yap
        try:
            muf_secim_elem = wait.until(EC.presence_of_element_located((By.ID, "muf_secim")))
            Select(muf_secim_elem).select_by_value("1")
            driver.execute_script("arguments[0].value = '1'; arguments[0].dispatchEvent(new Event('change'));", muf_secim_elem)
            wait_for_ajax_and_load(driver, timeout=5)
            logger.info(f"[{username_display}] Seçim şekli 'Dönem' olarak değiştirildi.")
        except Exception as e:
            logger.error(f"[{username_display}] 'Seçim Şekli' (muf_secim) bulunamadı veya değiştirilemedi: {str(e)[:50]}")

        logger.info(f"[{username_display}] AŞAMA 2 TARİH SEÇİMİ VE İNDİRME İŞLEMLERİ BAŞLATILIYOR...")

        # --- AŞAMA 2: Tarihleri Girme ve İndirme ---
        try:
            # Dropdown elementlerini bul
            baslangic_kutu = wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bas")))
            bitis_kutu = wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bit")))
            
            # Değerleri görünür metne göre (Visible Text) seç
            # (Seçeneklerin Value'su sıralı indeks, texti ise "2026/02" formatında)
            Select(baslangic_kutu).select_by_visible_text(period_value)
            driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", baslangic_kutu)
            
            Select(bitis_kutu).select_by_visible_text(period_value)
            driver.execute_script("arguments[0].dispatchEvent(new Event('change'));", bitis_kutu)
            
            logger.info(f"[{username_display}] İşlem Tarih Aralığı: Bitiş ve Başlangıç kutularına {period_value} başarıyla seçildi.")
            time.sleep(1)

        except Exception as e:
            logger.error(f"[{username_display}] Tarih girişi sırasında (Aşama 2) hata meydana geldi. İstenen tarih bulunamamış olabilir: {str(e)[:50]}")

        # Listele (secimBelirle_0) butonuna TEKRAR basıyoruz (Tabloyu Müfredata göre günceller)
        try:
            listele_btn = wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_0")))
            driver.execute_script("arguments[0].click();", listele_btn)
            logger.info(f"[{username_display}] 2. Listele butonuna basıldı. Müfredat Tablosu bekleniyor...")
            wait_for_ajax_and_load(driver, timeout=15)
            time.sleep(2)
        except Exception:
            logger.error(f"[{username_display}] Aşama 2: 'Listele' butonu (secimBelirle_0) bulunamadı!")
            return "error"

        # Müfredat Karti Pdf Döküm Al butonuna tıkla (readme'den: secimBelirle_mufredatKartiPdf)
        try:
            mufredat_pdf_btn = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "secimBelirle_mufredatKartiPdf")))
            logger.info(f"[{username_display}] Müfredat Kartı PDF belgesi indiriliyor...")
            driver.execute_script("arguments[0].click();", mufredat_pdf_btn)
            time.sleep(5) # İndirme için ağ süresi (Burası sonradan klasör içi kontrol mekanizmasına çevrilebilir)
        except Exception:
            logger.error(f"[{username_display}] 'Müfredat PDF Döküm Al' butonu çıkmadı! Kayıt olmayabilir.")
            return "error"
            
        logger.info(f"[{username_display}] İşveren sistemi üzerindeki iki evrağın indirme operasyonu tamamlandı.")
        return "success"
        
    except (TimeoutException, WebDriverException) as e:
        print(f"WebDriver exception during download: {e}")
        return "error"
    except Exception as e:
        print(f"Unexpected exception during download: {e}")
        return "error"
