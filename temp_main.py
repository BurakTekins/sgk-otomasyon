import argparse
import logging
import os
import sys
import time
import random
from datetime import datetime
from typing import Dict, Any, List

import pandas as pd

import shutil
import glob

from src.config import HEADLESS, DOWNLOAD_DIR
from src import browser_isveren as browser


def setup_logging() -> logging.Logger:
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)

    date_str = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"sgk_{date_str}.log")

    logger = logging.getLogger("sgk_otomasyon")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(console_handler)

    return logger


import threading

def run_automation(excel_path: str, period: str, gui_handler: logging.Handler = None, stop_event: threading.Event = None, is_headless: bool = True, output_dir: str = None):
    logger = setup_logging()
    if gui_handler and gui_handler not in logger.handlers:
        gui_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(gui_handler)

    logger.info(f"İşlem başlatılıyor... Dönem: {period}")
    logger.info(f"Kullanılacak Excel Dosyası: {excel_path}")

    try:
        df = pd.read_excel(excel_path, header=None, dtype=str)
        df = df.fillna("") # Boş değerleri nan yerine boş string yapar
    except Exception as e:
        logger.error(f"Excel dosyası okunamadı (Hata: {e})")
        return

    results: List[Dict[str, Any]] = []
    backoff_schedule = [5, 30, 120, 300]

    logger.info(f"Tarayıcı mekanizması hazırlanıyor ({'Arka Plan' if is_headless else 'Görünür'})...")
    drv = None
    guncel_sehir = "Bilinmeyen_Sehir"
    ana_dizin = output_dir if output_dir else os.path.dirname(os.path.dirname(__file__))

    def ensure_driver_alive():
        nonlocal drv
        for i in range(1, 4):
            if stop_event and stop_event.is_set():
                return False
            try:
                if drv is not None:
                    # Sadece pencere listesi değil, asıl baktığı pencere hayatta mı onu kontrol eder
                    _ = drv.current_window_handle
                    return True
            except:
                logger.warning("Tarayıcı kapandı veya odak koptu! Yeniden başlatılmaya çalışılıyor...")
                try: 
                    drv.quit()
                except: 
                    pass
                drv = None

            try:
                drv = browser.init_driver(is_headless)
                return True
            except Exception as e:
                logger.error(f"Tarayıcı açılamadı, tekrar deneniyor ({i}/3)...")
                time.sleep(2)
                
        logger.error("\nKRİTİK HATA: Tarayıcı 3 kez denenmesine rağmen AÇILAMADI / KURTARILAMADI!\nLüften Google Chrome güncellemelerinizi veya internet bağlantınızı kontrol edin. İşlem tamamen iptal ediliyor.")
        return False

    for index, row in df.iterrows():
        if len(row) <= 4:
            logger.warning(f"Excel satır {index + 2} atlanıyor: Eksik veya hatalı veri (Yeterli sütun yok).")
            continue

        # YENİ EKLENEN KISIM 1: ŞEHRİ YAKALA
        mevcut_sube_adi = str(row[0]).strip()
        if mevcut_sube_adi.endswith('.0'): mevcut_sube_adi = mevcut_sube_adi[:-2]

        # Eğer Kullanıcı Adı boşsa ve Şube/Şehir kısmı (Index 0) doluysa, bu bir şehir başlığıdır
        if (not str(row[1]).strip() or str(row[1]).strip() == "nan") and (mevcut_sube_adi and mevcut_sube_adi != "nan"):
            guncel_sehir = mevcut_sube_adi
            logger.info(f"==> Yeni Şehir Tespit Edildi: {guncel_sehir}")
            continue

        username_part1    = str(row[1]).strip()
        username_part2    = str(row[2]).strip()
        system_password   = str(row[3]).strip()
        workplace_password = str(row[4]).strip()

        # Eğer sayısal değerler .0 ile bittiyse (float okunma ihtimaline karşı) temizle
        if username_part1.endswith('.0'): username_part1 = username_part1[:-2]
        if username_part2.endswith('.0'): username_part2 = username_part2[:-2]
        if system_password.endswith('.0'): system_password = system_password[:-2]
        if workplace_password.endswith('.0'): workplace_password = workplace_password[:-2]

        username_display  = f"{username_part1}/{username_part2}"

        if not username_part1 or username_part1 == "nan":
            continue

        # YENİ EKLENEN KISIM 2: KLASÖR YOLLARINI OLUŞTUR
        ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
        sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)
        
        os.makedirs(ortak_klasor, exist_ok=True)
        if mevcut_sube_adi and mevcut_sube_adi != "nan":
            os.makedirs(sube_klasor, exist_ok=True)

        logger.info(f"--- Sıradaki Hesap İşleniyor: {username_display} ---")

        status     = "max_retry_exceeded"
        last_error = ""
        total_attempts = 0
        success    = False
        
        # Kullanıcı DURDUR butonuna basarsa
        if stop_event and stop_event.is_set():
            logger.warning("Bot işlemleri kullanıcı tarafından DURDURULDU (İptal edildi).")
            break

        if not ensure_driver_alive():
            if stop_event: stop_event.set()
            break

        # Her yeni hesapta eski oturum (varsa) temizlensin
        try:
            drv.delete_all_cookies()
        except:
            pass

        for attempt_num in range(1, 6):
            if stop_event and stop_event.is_set():
                logger.warning("Bot işlemleri kullanıcı tarafından DURDURULDU.")
                break
                
            if not ensure_driver_alive():
                if stop_event: stop_event.set()
                break

            total_attempts = attempt_num
            logger.info(f"[{username_display}] Sisteme giriş deneniyor... Deneme: {attempt_num}/5")

            captcha_fails = 0

            while captcha_fails < 3:
                is_retry = (captcha_fails > 0)
                result = browser.login(drv, username_part1, username_part2, system_password, workplace_password, is_captcha_retry=is_retry)
                
                if result == "success":
                    logger.info(f"[{username_display}] Sisteme giriş yapıldı! Belgeler aranıyor...")
                    dl_result = browser.download_documents(drv, period, logger, username_display)

                    if dl_result == "success":
                        status = "success"
                        last_error = ""
                        success = True
                        logger.info(f"[{username_display}] PDF Belgeleri BAŞARIYLA İNDİRİLDİ.")

                        # YENİ EKLENEN KISIM 3: DOSYA TAŞIMA VE KLASÖRLEME
                        pdf_files = glob.glob(os.path.join(DOWNLOAD_DIR, "*.pdf"))
                        for pdf_file in pdf_files:
                            dosya_adi = os.path.basename(pdf_file)
                            
                            # Asgari Destek ise
                            if "AsgariDestek" in dosya_adi:
                                yeni_ad = f"{mevcut_sube_adi}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else dosya_adi
                                hedef = os.path.join(ortak_klasor, yeni_ad)
                                
                                # Dosya zaten varsa üzerine yazmamak için (Hata payı)
                                counter = 1
                                while os.path.exists(hedef):
                                    yeni_ad_farkli = f"{mevcut_sube_adi}_{counter}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else f"{dosya_adi.replace('.pdf', '')}_{counter}.pdf"
                                    hedef = os.path.join(ortak_klasor, yeni_ad_farkli)
                                    counter += 1
                                    
                                shutil.move(pdf_file, hedef)
                            
                            # Diğer Dosyalar ise
                            elif any(kalip in dosya_adi for kalip in ["MufredatKarti", "SGK_TahakkukFisi", "SGK_HizmetFisi"]):
                                hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                                hedef = os.path.join(hedef_dizin, dosya_adi)
                                shutil.move(pdf_file, hedef)
                            else:
                                # Tanımlı olmayan başka bir pdf indiyse bunu da şube klasörüne atalım
                                hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                                shutil.move(pdf_file, os.path.join(hedef_dizin, dosya_adi))

                    elif dl_result == "no_data":
                        status = "success_no_data"
                        last_error = "no_data_for_period"
                        success = True
                        logger.warning(f"[{username_display}] Bu döneme '{period}' ait herhangi bir onaylı belge bulunamadı.")
                    else:
                        status = "download_error"
                        last_error = "download_failed"
                        success = True  # login başarılıydı, download ayrı sorun
                        logger.error(f"[{username_display}] Giriş yapıldı FAKAT indirme sırasında sistemsel hata çıktı!")
                    break

                elif result == "captcha_fail":
                    captcha_fails += 1
                    logger.warning(f"[{username_display}] Güvenlik kodu hatalı / okunmadı ({captcha_fails}/3)")
                    last_error = "captcha_fail"
                    # Captcha hatasında uygulamanın nefes alması için 3 saniye durakla
                    time.sleep(3)
                    continue

                elif result == "site_error":
                    logger.warning(f"[{username_display}] SGK Hatası: Müşteri şifresi yanlış veya kullanıcı kayıtlı değil.")
                    last_error = "site_error"
                    break

                elif result == "unknown_error":
                    logger.error(f"[{username_display}] SGK Bağlantısı Sırasında Bilinmeyen Bir Hata Oluştu.")
                    last_error = "unknown_error"
                    break

            if success:
                break

            if attempt_num < 5:
                wait_time = backoff_schedule[attempt_num - 1]
                logger.info(f"[{username_display}] Tekrar denemek için bekleniyor: {wait_time} saniye...")
                time.sleep(wait_time)
            else:
                logger.error(f"[{username_display}] 5 kere denenmesine rağmen VAZGEÇİLDİ. Son Hata Nedeni: {last_error}")

        # Test: tarayıcıyı incelemek için beklet
        # print("\n" + "="*60)
        # input("👀 İncelemen bittikten sonra ENTER'a bas...")
        # print("="*60 + "\n")

        results.append({
            "username": username_display,
            "status": status,
            "attempts": total_attempts,
            "last_error": last_error
        })

    logger.info("--------------------")
    logger.info(f"Yüklenen Toplam Hesap Sayısı: {len(results)}")

    successful = [r for r in results if r["status"] in ("success", "success_no_data")]
    failed     = [r for r in results if r["status"] not in ("success", "success_no_data")]
    
    logger.info(f"Tamamlanan İşlem         : {len(successful)}")
    logger.info(f"Hata Veren/Olmayan İşlem : {len(failed)}")

    if failed:
        logger.warning("\n--- Başarısız Olan Müşteriler ---")
        for r in failed:
            logger.warning(f" > {r['username']} (Hata Sebebi: {r['last_error']}, Deneme Sayısı: {r['attempts']})")    # Tüm işlemler bitince kapat
    try:
        if drv is not None:
            drv.quit()
    except:
        pass


def main():
    parser = argparse.ArgumentParser(description="SGK Otomasyon")
    parser.add_argument("--excel", required=True, help="Path to the Excel file")
    parser.add_argument("--period", required=True, help="Period (e.g., 2026-02)")
    parser.add_argument("--output", required=False, default=None, help="Output directory path")
    args = parser.parse_args()
    
    run_automation(args.excel, args.period, is_headless=HEADLESS, output_dir=args.output)

if __name__ == "__main__":
    main()