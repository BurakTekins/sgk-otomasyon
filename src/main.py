import argparse
import logging
import os
import sys
import subprocess
import time
import random
import heapq
from collections import defaultdict
from typing import Dict, Any, List
from datetime import datetime, timedelta

import pandas as pd
import shutil
import glob
import concurrent.futures
import threading

from src.config import HEADLESS, DOWNLOAD_DIR
from src import browser_isveren
from src import browser as browser_ebildirge

def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger, target_module, target_system_name, visible_lock=None, file_move_lock=None, error_state=None, error_callback=None, tracking_file=None):
    if stop_event and stop_event.is_set():
        return {
            "username": f"[{task_dict['sehir']}-{task_dict['sube']}] {task_dict['user1']}/{task_dict['user2']}",
            "status": "stopped",
            "last_error": "Sistem durduruldu",
            "original_row": task_dict.get("original_row", []),
            "muhur_yolu": task_dict.get("muhur_yolu"),
            "sehir": task_dict["sehir"],
            "sube": task_dict["sube"],
            "user1": task_dict["user1"]
        }

    guncel_sehir = task_dict["sehir"]
    mevcut_sube_adi = task_dict["sube"]
    username_part1 = task_dict["user1"]
    username_part2 = task_dict["user2"]
    system_password = task_dict["sys_pass"]
    workplace_password = task_dict["work_pass"]
    username_display = f"[{guncel_sehir}-{mevcut_sube_adi}] {username_part1}/{username_part2}"

    task_start_time = datetime.now()

    ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
    sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)
    
    os.makedirs(ortak_klasor, exist_ok=True)
    if mevcut_sube_adi and mevcut_sube_adi != "nan":
        os.makedirs(sube_klasor, exist_ok=True)

    temp_dl_dir = os.path.join(ana_dizin, "temp", f"dl_{target_system_name}_{guncel_sehir}_{mevcut_sube_adi.replace('/', '_')}_{username_part1}")
    os.makedirs(temp_dl_dir, exist_ok=True)

    logger.info(f"--- Görev Başlatılıyor ({target_system_name}): {username_display} ---")

    task_is_headless = is_headless
    if not is_headless and visible_lock is not None:
        if not visible_lock.acquire(blocking=False):
            task_is_headless = True

    drv = None
    def ensure_driver_alive():
        nonlocal drv
        for i in range(1, 4):
            if stop_event and stop_event.is_set(): return False
            try:
                if drv is not None:
                    _ = drv.current_window_handle
                    return True
            except:
                try: drv.quit()
                except: pass
                drv = None
            try:
                drv = browser_isveren.init_driver(task_is_headless, download_dir=temp_dl_dir)
                return True
            except Exception as e:
                logger.error(f"[{username_display}] Tarayıcı açılamadı, tekrar deneniyor ({i}/3)... Hata: {str(e)[:150]}")
                time.sleep(2)
        return False

    status = "failed"
    last_error = ""
    success = False
    current_ip = "Bilinmiyor"

    try:
        if not stop_event.is_set() and ensure_driver_alive():
            try:
                for f_name in os.listdir(temp_dl_dir):
                    f_path = os.path.join(temp_dl_dir, f_name)
                    if os.path.isfile(f_path): os.remove(f_path)
                    elif os.path.isdir(f_path): shutil.rmtree(f_path)
            except Exception: pass

            try: 
                drv.delete_all_cookies()
                drv.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
            except: pass

            def run_module(driver_instance, mod, label):
                fails = 0
                while fails < 5:  # <-- CAPTCHA HATA SINIRI 5 YAPILDI
                    if stop_event and stop_event.is_set(): 
                        return "stopped"
                        
                    logger.info(f"[{username_display}] {label} sistemine giriş deneniyor... ")
                    res = mod.login(driver_instance, username_part1, username_part2, system_password, workplace_password, is_captcha_retry=(fails > 0))
                    if res == "success":
                        logger.info(f"[{username_display}] {label} sistemine girildi! İndirme başlatılıyor...")
                        dl = mod.download_documents(driver_instance, period, logger, username_display, download_dir=temp_dl_dir)
                        return dl
                    elif res == "captcha_fail":
                        fails += 1
                        time.sleep(3)
                        continue
                    elif res == "browser_crash":
                        return "browser_crash"
                    else:
                        return res 
                return "captcha_fail"

            try:
                # Modül dışarıdan parametre olarak alınıyor (E-Bildirge veya İşveren)
                islem_res = run_module(drv, target_module, target_system_name)
                
                if islem_res == "browser_crash":
                    logger.warning(f"[{username_display}] Tarayıcı çöktü, yeniden başlatılıp aynı firma deneniyor...")
                    try: drv.quit()
                    except: pass
                    drv = None
                    if ensure_driver_alive():
                        islem_res = run_module(drv, target_module, target_system_name)
                    else:
                        islem_res = "unknown_error"

                if islem_res in ("success", "no_data"):
                    success = True
                    if islem_res == "no_data":
                        status = "no_data"
                        last_error = "Belge bulunamadı"
                        logger.warning(f"[{username_display}] {target_system_name} sisteminde belge bulunamadı, Hatalı listesine eklenecek.")
                    else:
                        status = "success"
                        last_error = ""
                        logger.info(f"[{username_display}] {target_system_name} TAMAMLANDI. PDF'ler Taşınıyor...")
                            
                    wait_for_crdownload = 0
                    while glob.glob(os.path.join(temp_dl_dir, "*.crdownload*")) and wait_for_crdownload < 15:
                        logger.info(f"[{username_display}] .crdownload uzantılı inen dosyalar var, taşıma için bekleniyor...")
                        time.sleep(1)
                        wait_for_crdownload += 1

                    pdf_files = glob.glob(os.path.join(temp_dl_dir, "*.pdf"))
                    for pdf_file in pdf_files:
                        dosya_adi = os.path.basename(pdf_file)
                        
                        # Yeni dinamik filtre: Dosya adı doğrudan Excel'deki Şube Adı (A Sütunu) ile aynıysa 
                        # VEYA standart AsgariDestek isimlerini içeriyorsa bu Asgari Ücret Desteği belgesidir.
                        is_asgari_destek = (dosya_adi == f"{mevcut_sube_adi}.pdf") or ("AsgariDestek" in dosya_adi) or ("Asgari_Ucret_Destegi" in dosya_adi)

                        if is_asgari_destek:
                            yeni_ad = f"{mevcut_sube_adi}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else dosya_adi
                            if file_move_lock: file_move_lock.acquire()
                            try:
                                hedef = os.path.join(ortak_klasor, yeni_ad)
                                counter = 1
                                while os.path.exists(hedef):
                                    yeni_ad_farkli = f"{mevcut_sube_adi}_{counter}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else f"{dosya_adi.replace('.pdf', '')}_{counter}.pdf"
                                    hedef = os.path.join(ortak_klasor, yeni_ad_farkli)
                                    counter += 1
                                shutil.move(pdf_file, hedef)
                            finally:
                                if file_move_lock: file_move_lock.release()
                        else:
                            hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                            if file_move_lock: file_move_lock.acquire()
                            try:
                                hedef = os.path.join(hedef_dizin, dosya_adi)
                                counter = 1
                                while os.path.exists(hedef):
                                    gen_ad = f"{dosya_adi.replace('.pdf', '')}_{counter}.pdf"
                                    hedef = os.path.join(hedef_dizin, gen_ad)
                                    counter += 1
                                shutil.move(pdf_file, hedef)
                            finally:
                                if file_move_lock: file_move_lock.release()
                elif islem_res == "captcha_fail":
                    last_error = "Birçok kez Captcha Hatası"
                    status = "site_error"
                elif islem_res in ("site_error", "unknown_error", "waf_error", "pdf_icerik_uyumsuz"):
                    last_error = islem_res
                    if islem_res == "waf_error": status = "waf_error"
                else:
                    last_error = "download_failed"
                    status = "download_error"

            except Exception as e:
                logger.error(f"Sistem çalıştırılırken hata: {e}")
                last_error = "unknown_error"

            if last_error == "waf_error":
                logger.warning(f"[{username_display}] WAF (Anti-Bot) engeli tespit edildi.")

        if success and status == "success":
            muhur_yolu = task_dict.get("muhur_yolu")
            if muhur_yolu:
                try: open(muhur_yolu, 'w').close()
                except Exception as e: logger.error(f"[{username_display}] Mühür dosyası oluşturulamadı: {e}")

    finally:
        try:
            if drv: drv.quit()
        except: pass
        if not task_is_headless and visible_lock is not None:
            try: visible_lock.release()
            except: pass
        try: shutil.rmtree(temp_dl_dir, ignore_errors=True)
        except: pass

    if error_state is not None:
        with error_state["lock"]:
            if status in ("success", "no_data"):
                error_state["consecutive_fails"] = 0
                error_state["consecutive_waf"] = 0
            elif status == "waf_error":
                error_state["consecutive_waf"] += 1
                if error_state["consecutive_waf"] >= 11:
                    msg = "Üst üste 11 kez WAF hatası alındı, SGK sisteminde sorun olabilir. Sistem durduruluyor!"
                    logger.critical(msg)
                    if error_callback: error_callback(msg)
                    if stop_event: stop_event.set()
            elif last_error in ("site_error", "unknown_error", "max_retry_exceeded", "download_failed"):
                error_state["consecutive_fails"] += 1
                error_state["consecutive_waf"] = 0
                if error_state["consecutive_fails"] >= 50: # <-- HATA SINIRI 50 YAPILDI
                    msg = "Üst üste 50 sunucu hatası alındı, sistem durduruluyor!"
                    logger.critical(msg)
                    if error_callback: error_callback(msg)
                    if stop_event: stop_event.set()

    import openpyxl
    if tracking_file is None:
        tracking_file = os.path.join(ana_dizin, f"Canli_Islem_Kaydi_{target_system_name}_{period}_1.xlsx")

    durum_raporu = ""
    if status == "success": durum_raporu = "✅ Başarılı"
    elif status == "no_data": durum_raporu = "❌ Belge Yok"
    elif status == "waf_error": durum_raporu = "❌ WAF Hatası"
    elif status == "stopped": durum_raporu = "❌ Durduruldu"
    else: durum_raporu = f"❌ {last_error}" if last_error else "❌ Hata"

    try:
        if file_move_lock: file_move_lock.acquire()
        
        task_end_time = datetime.now()
        diff_sec = (task_end_time - task_start_time).total_seconds()
        mins, secs = divmod(int(diff_sec), 60)
        gecen_sure = f"{mins}dk {secs}sn"
        baslangic_str = task_start_time.strftime("%d-%m-%Y %H:%M:%S")
        bitis_str = task_end_time.strftime("%d-%m-%Y %H:%M:%S")
        
        if os.path.exists(tracking_file):
            wb = openpyxl.load_workbook(tracking_file)
            ws = wb.active
        else:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["Sistem", "Başlangıç Zamanı", "Bitiş Zamanı", "Geçen Süre", "B_Sütunu", "C_Sütunu", "IP Adresi", "Durum"])
        
        ws.append([target_system_name, baslangic_str, bitis_str, gecen_sure, username_part1, username_part2, current_ip, durum_raporu])
        for col in ["A", "B", "C", "D", "E", "F", "G", "H"]: ws.column_dimensions[col].width = 20
        wb.save(tracking_file)
    except Exception as e:
        logger.error(f"Excel Log Hatası: {e}")
    finally:
        if file_move_lock: file_move_lock.release()

    if not (stop_event and stop_event.is_set()):
        if status == "success":
            logger.info(f"[{username_display}] İşlem bitti (Durum: {durum_raporu}). Yeni firmaya geçiliyor...")
        elif status == "no_data":
            logger.warning(f"[{username_display}] GİRİŞ BAŞARILI ANCAK BELGE BULUNAMADI ({durum_raporu}). Sistem bu firmayı atlıyor...")
        else:
            logger.warning(f"[{username_display}] GİRİŞ YAPILAMADI ({durum_raporu}). Sistem bu firmayı atlıyor...")

    return {
        "username": username_display,
        "status": status,
        "last_error": last_error,
        "original_row": task_dict.get("original_row", []),
        "muhur_yolu": task_dict.get("muhur_yolu"),
        "sehir": guncel_sehir,
        "sube": mevcut_sube_adi,
        "user1": username_part1,
        "system_name": target_system_name
    }

def setup_logging() -> logging.Logger:
    
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    log_dir = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)

    try:
        otuz_gun_once = datetime.now() - timedelta(days=60)
        for root, dirs, files in os.walk(log_dir):
            for file in files:
                if file.startswith("sgk_") and file.endswith(".log"):
                    dosya_yolu = os.path.join(root, file)
                    dosya_zamani = datetime.fromtimestamp(os.path.getctime(dosya_yolu))
                    if dosya_zamani < otuz_gun_once:
                        os.remove(dosya_yolu)
    except Exception:
        pass 

    date_str = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"sgk_{date_str}.log")

    logger = logging.getLogger("sgk_otomasyon")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(console_handler)

    return logger

def run_automation(excel_path: str, period: str, gui_handler: logging.Handler = None, stop_event: threading.Event = None, is_headless: bool = True, output_dir: str = None, progress_callback=None, error_callback=None):
    if stop_event is None:
        stop_event = threading.Event()
        
    logger = setup_logging()
    if gui_handler and gui_handler not in logger.handlers:
        gui_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(gui_handler)

    logger.info(f"İşlem başlatılıyor... Dönem: {period}")
    logger.info(f"Kullanılacak Excel Dosyası: {excel_path}")

    try:
        df = pd.read_excel(excel_path, header=None, dtype=str)
        df = df.fillna("")
    except Exception as e:
        logger.error(f"Excel dosyası okunamadı (Hata: {e})")
        if error_callback:
            error_callback(f"Excel dosyası okunamadı (Hata: {e})")
        return

    from src.config import BASE_DIR
    ana_dizin = output_dir if output_dir else str(BASE_DIR)

    checkpoints_dir = os.path.join(ana_dizin, "checkpoints")
    os.makedirs(checkpoints_dir, exist_ok=True)

    # =====================================================================
    # tracking_counter: Canlı işlem kaydı VE hatalılar exceli için ortak
    # sayaç. Her çalıştırmada yeni numaralı dosya açılır, üstüne yazılmaz.
    # =====================================================================
    tracking_counter = 1
    while (
        os.path.exists(os.path.join(ana_dizin, f"Canli_Islem_Kaydi_EBildirge_{period}_{tracking_counter}.xlsx")) or
        os.path.exists(os.path.join(ana_dizin, f"Canli_Islem_Kaydi_Isveren_{period}_{tracking_counter}.xlsx")) or
        os.path.exists(os.path.join(ana_dizin, f"Hatalilar_EBildirge_{period}_{tracking_counter}.xlsx")) or
        os.path.exists(os.path.join(ana_dizin, f"Hatalilar_Isveren_{period}_{tracking_counter}.xlsx"))
    ):
        tracking_counter += 1
        
    tracking_file_ebildirge = os.path.join(ana_dizin, f"Canli_Islem_Kaydi_EBildirge_{period}_{tracking_counter}.xlsx")
    tracking_file_isveren   = os.path.join(ana_dizin, f"Canli_Islem_Kaydi_Isveren_{period}_{tracking_counter}.xlsx")
    hatalilar_file_ebildirge = os.path.join(ana_dizin, f"Hatalilar_EBildirge_{period}_{tracking_counter}.xlsx")
    hatalilar_file_isveren   = os.path.join(ana_dizin, f"Hatalilar_Isveren_{period}_{tracking_counter}.xlsx")

    error_state = {"consecutive_fails": 0, "consecutive_waf": 0, "lock": threading.Lock()}
    file_move_lock = threading.Lock()
    
    error_labels_map = {
        "site_error": "SGK Sitesi / Şifre Hatası",
        "unknown_error": "Bilinmeyen Hata / Çökme",
        "waf_error": "SGK Anti-Bot (WAF) Engeli",
        "max_retry_exceeded": "5 Deneme Hakkı Tükendi",
        "captcha_fail": "Sürekli Captcha Hatası",
        "download_failed": "İndirme Zaman Aşımı",
        "no_data": "Sistemde belge bulunamadı",
        "pdf_icerik_uyumsuz": "PDF İçi Hata: Yanlış Dönem"
    }

    all_results_ebildirge = {}
    all_results_isveren = {}
    
    # Final özeti için genel değişkenler
    toplam_firma_sayisi = 0
    genel_basarili = 0

    # Tüm task'ları ilk turda bir kez toplayıp saklıyoruz
    # Sistem erken kapanırsa "henüz denenmedi" tespiti için lazım
    all_tasks_ebildirge = []  # tüm turlar boyunca oluşturulan tüm unique task'lar
    all_tasks_isveren   = []

    # ================= TUR SİSTEMİ BAŞLANGICI =================
    MAX_TUR = 5
    for tur in range(1, MAX_TUR + 1):        
        if stop_event.is_set():
            break

        logger.info(f"========== {tur}. TUR BAŞLIYOR ==========")
        if tur > 1:
            logger.info(f"{tur-1}. Turda başarısız olan hesaplar toplanıyor ve {tur}. TUR için yeniden sisteme sokuluyor...")

        tasks_ebildirge = []
        tasks_isveren = []
        guncel_sehir = "Bilinmeyen_Sehir"
        skipped_count_ebildirge = 0
        skipped_count_isveren = 0

        for index, row in df.iterrows():
            if len(row) <= 4:
                continue

            mevcut_sube_adi = str(row[0]).strip()
            if mevcut_sube_adi.endswith('.0'): mevcut_sube_adi = mevcut_sube_adi[:-2]

            if (not str(row[1]).strip() or str(row[1]).strip() == "nan") and (mevcut_sube_adi and mevcut_sube_adi != "nan"):
                guncel_sehir = mevcut_sube_adi
                continue

            username_part1    = str(row[1]).strip()
            username_part2    = str(row[2]).strip()
            system_password   = str(row[3]).strip()
            workplace_password = str(row[4]).strip()

            if username_part1.endswith('.0'): username_part1 = username_part1[:-2]
            if username_part2.endswith('.0'): username_part2 = username_part2[:-2]
            if system_password.endswith('.0'): system_password = system_password[:-2]
            if workplace_password.endswith('.0'): workplace_password = workplace_password[:-2]

            if not username_part1 or username_part1 == "nan":
                 continue

            safe_sehir = str(guncel_sehir).replace('/', '_').replace('\\', '_')
            safe_sube = str(mevcut_sube_adi).replace('/', '_').replace('\\', '_')
            
            muhur_yolu_ebildirge = os.path.join(checkpoints_dir, f"tamamlandi_ebildirge_{safe_sehir}_{safe_sube}_{username_part1}_{period}")
            muhur_yolu_isveren = os.path.join(checkpoints_dir, f"tamamlandi_isveren_{safe_sehir}_{safe_sube}_{username_part1}_{period}")

            ortak_dict = {
                "sehir": guncel_sehir,
                "sube": mevcut_sube_adi,
                "user1": username_part1,
                "user2": username_part2,
                "sys_pass": system_password,
                "work_pass": workplace_password,
                "original_row": row.values.tolist()
            }

            if os.path.exists(muhur_yolu_ebildirge):
                skipped_count_ebildirge += 1
            else:
                t_eb = ortak_dict.copy()
                t_eb["muhur_yolu"] = muhur_yolu_ebildirge
                tasks_ebildirge.append(t_eb)

            if os.path.exists(muhur_yolu_isveren):
                skipped_count_isveren += 1
            else:
                t_is = ortak_dict.copy()
                t_is["muhur_yolu"] = muhur_yolu_isveren
                tasks_isveren.append(t_is)

        # İlk turda tüm task listesini kaydet (henüz denenmedi tespiti için)
        if tur == 1:
            all_tasks_ebildirge = list(tasks_ebildirge)
            all_tasks_isveren   = list(tasks_isveren)

            toplam_firma_sayisi = len(tasks_ebildirge) + len(tasks_isveren) + skipped_count_ebildirge + skipped_count_isveren
            genel_basarili = skipped_count_ebildirge + skipped_count_isveren
            logger.info(f"Hafızaya alınan E-Bildirge görev sayısı: {len(tasks_ebildirge)} (Atlanan: {skipped_count_ebildirge})")
            logger.info(f"Hafızaya alınan İşveren görev sayısı: {len(tasks_isveren)} (Atlanan: {skipped_count_isveren})")
        else:
            logger.info(f"{tur}. Tura kalan E-Bildirge görev sayısı: {len(tasks_ebildirge)}")
            logger.info(f"{tur}. Tura kalan İşveren görev sayısı: {len(tasks_isveren)}")
        
        # Çift progress bar için anlık sayaçlar
        eb_total = len(tasks_ebildirge)
        eb_completed, eb_success, eb_fail = 0, 0, 0
        
        isv_total = len(tasks_isveren)
        isv_completed, isv_success, isv_fail = 0, 0, 0

        if len(tasks_ebildirge) == 0 and len(tasks_isveren) == 0:
            if tur == 1:
                logger.info("Tüm listeler (E-Bildirge ve İşveren) zaten başarıyla tamamlanmış veya liste boş! Çıkılıyor.")
            else:
                logger.info("2. Tura gerek kalmadı, 1. Turda her şey eksiksiz tamamlandı!")
            
            if progress_callback:
                progress_callback(0, 0, 0, 0, 0, 0, 0, 0)
            break
        
        # Arayüzü tur başında sıfırla
        if progress_callback:
            progress_callback(eb_completed, eb_total, eb_success, eb_fail, isv_completed, isv_total, isv_success, isv_fail)
        
        BACKOFF_SCHEDULE = [3600, 7200] 
        
        groups_ebildirge = {}
        for t in tasks_ebildirge:
            u1 = t["user1"]
            if u1 not in groups_ebildirge:
                groups_ebildirge[u1] = {"tasks": [], "current_idx": 0, "backoff_level": 0, "available_at": datetime.now()}
            groups_ebildirge[u1]["tasks"].append(t)

        groups_isveren = {}
        for t in tasks_isveren:
            u1 = t["user1"]
            if u1 not in groups_isveren:
                groups_isveren[u1] = {"tasks": [], "current_idx": 0, "backoff_level": 0, "available_at": datetime.now()}
            groups_isveren[u1]["tasks"].append(t)

        # --- ANA ASENKRON DÖNGÜ (TUR İÇİ) ---
        while True:
            if stop_event.is_set():
                break
                
            now = datetime.now()
            
            musait_ebildirge = [g for g in groups_ebildirge.values() if g["available_at"] <= now and g["current_idx"] < len(g["tasks"])]
            
            grup = None
            hedef_modul = None
            hedef_sistem_adi = ""
            hedef_tracking_file = ""
            
            if musait_ebildirge:
                grup = max(musait_ebildirge, key=lambda x: len(x["tasks"]) - x["current_idx"])
                hedef_modul = browser_ebildirge
                hedef_sistem_adi = "E-BİLDİRGE"
                hedef_tracking_file = tracking_file_ebildirge
                
            else:
                musait_isveren = [g for g in groups_isveren.values() if g["available_at"] <= now and g["current_idx"] < len(g["tasks"])]
                
                if musait_isveren:
                    grup = max(musait_isveren, key=lambda x: len(x["tasks"]) - x["current_idx"])
                    hedef_modul = browser_isveren
                    hedef_sistem_adi = "İŞVEREN"
                    hedef_tracking_file = tracking_file_isveren
                    
                else:
                    bekleyen_eb = [g for g in groups_ebildirge.values() if g["current_idx"] < len(g["tasks"])]
                    bekleyen_isv = [g for g in groups_isveren.values() if g["current_idx"] < len(g["tasks"])]
                    bekleyen_tumu = bekleyen_eb + bekleyen_isv
                    
                    if not bekleyen_tumu:
                        break # Bu turun kuyrukları sıfırlandı
                        
                    en_yakin = min(bekleyen_tumu, key=lambda x: x["available_at"])
                    bekleme = (en_yakin["available_at"] - datetime.now()).total_seconds()
                    
                    if bekleme > 0:
                        logger.info(f"[{tur}. TUR] Tüm şifreler süreli beklemeye (WAF) alındı. En yakın {bekleme:.0f} saniye sonra açılacak. Uyku moduna geçiliyor...")
                        time.sleep(min(bekleme, 30))
                    continue

            task = grup["tasks"][grup["current_idx"]]
            
            try:
                # KİLİTLENMEYE KARŞI "ZAMAN AŞIMI (TIMEOUT)" KORUMASI 
                executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                future = executor.submit(
                    process_single_task,
                    task, 
                    ana_dizin, 
                    period, 
                    stop_event, 
                    is_headless, 
                    logger, 
                    hedef_modul,
                    hedef_sistem_adi,
                    None, 
                    file_move_lock, 
                    error_state, 
                    error_callback, 
                    hedef_tracking_file
                )
                
                try:
                    # 120 saniye (2 dakika) bekle. Tepki yoksa kilitlenmiş demektir, hataya düşür!
                    res = future.result(timeout=120) 
                    executor.shutdown(wait=False)
                except concurrent.futures.TimeoutError:
                    executor.shutdown(wait=False)
                    kilitli_hesap = f"[{task['sehir']}-{task['sube']}] {task['user1']}/{task['user2']}"
                    logger.error(f"❌ {kilitli_hesap} SİSTEM KİLİTLENDİ (TIMEOUT)! 3 dakika boyunca tepki gelmedi. Zorla atlanıyor...")
                    
                    res = {
                        "username": kilitli_hesap,
                        "status": "download_error",
                        "last_error": "Zaman Aşımı (Kilitlenme)",
                        "original_row": task.get("original_row", []),
                        "muhur_yolu": task.get("muhur_yolu")
                    }

                kullanici_anahtari = res["username"]

                if hedef_sistem_adi == "E-BİLDİRGE":
                    all_results_ebildirge[kullanici_anahtari] = res
                else:
                    all_results_isveren[kullanici_anahtari] = res
                
                if res["status"] in ("success", "no_data"):
                    grup["current_idx"] += 1
                    grup["backoff_level"] = 0
                elif res["status"] == "waf_error":
                    bekleme_saniye = BACKOFF_SCHEDULE[grup["backoff_level"]]
                    grup["available_at"] = datetime.now() + timedelta(seconds=bekleme_saniye)
                    grup["backoff_level"] = min(grup["backoff_level"] + 1, len(BACKOFF_SCHEDULE) - 1)
                    logger.warning(f"[{res['username']}] {hedef_sistem_adi} WAF nedeniyle beklemeye alındı: {bekleme_saniye//60} dakika.")
                else:
                    grup["current_idx"] += 1
                    
                if res["last_error"] in error_labels_map:
                    res["last_error"] = error_labels_map[res["last_error"]]

                if res["status"] != "waf_error":
                    # Başarılı sayacı global olarak artsın
                    if res["status"] == "success":
                        genel_basarili += 1
                        
                    if hedef_sistem_adi == "E-BİLDİRGE":
                        eb_completed += 1
                        if res["status"] == "success": eb_success += 1
                        else: eb_fail += 1
                    else:
                        isv_completed += 1
                        if res["status"] == "success": isv_success += 1
                        else: isv_fail += 1
                        
                    if progress_callback:
                        progress_callback(eb_completed, eb_total, eb_success, eb_fail, isv_completed, isv_total, isv_success, isv_fail)

            except Exception as e:
                logger.error(f"Görev sırasında beklenmeyen hata: {e}", exc_info=True)
                grup["current_idx"] += 1
                
                if hedef_sistem_adi == "E-BİLDİRGE":
                    eb_completed += 1
                    eb_fail += 1
                else:
                    isv_completed += 1
                    isv_fail += 1
                    
                if progress_callback:
                    progress_callback(eb_completed, eb_total, eb_success, eb_fail, isv_completed, isv_total, isv_success, isv_fail)

    # ================= TÜM TURLAR BİTTİ, FİNAL HESAPLAŞMA =================
    logger.info("--------------------")
    logger.info(f"Tüm turlar tamamlandı. Sonuçlar derleniyor...")

    # --- E-BİLDİRGE HATALILAR ---
    hatalilar_ebildirge = []

    # 1. Denendi ama başarısız olanlar
    for r_dict in all_results_ebildirge.values():
        if r_dict.get("status") not in ("success", "stopped"):
            df_row = r_dict.get("original_row", [])
            if df_row:
                satir = df_row.copy()
                if len(satir) < 6: satir.extend([""] * (6 - len(satir)))
                satir[5] = r_dict.get("last_error", "Bilinmeyen Hata")
                hatalilar_ebildirge.append(satir)

    # 2. Hiç denenmeyenler (all_results'a girmemiş task'lar)
    denenen_kullanici_anahtarlari_eb = set(all_results_ebildirge.keys())
    for task in all_tasks_ebildirge:
        anahtar = f"[{task['sehir']}-{task['sube']}] {task['user1']}/{task['user2']}"
        if anahtar not in denenen_kullanici_anahtarlari_eb:
            df_row = task.get("original_row", [])
            if df_row:
                satir = df_row.copy()
                if len(satir) < 6: satir.extend([""] * (6 - len(satir)))
                satir[5] = "Henüz Denenmedi"
                hatalilar_ebildirge.append(satir)

    # --- İŞVEREN HATALILAR ---
    hatalilar_isveren = []

    # 1. Denendi ama başarısız olanlar
    for r_dict in all_results_isveren.values():
        if r_dict.get("status") not in ("success", "stopped"):
            df_row = r_dict.get("original_row", [])
            if df_row:
                satir = df_row.copy()
                if len(satir) < 6: satir.extend([""] * (6 - len(satir)))
                satir[5] = r_dict.get("last_error", "Bilinmeyen Hata")
                hatalilar_isveren.append(satir)

    # 2. Hiç denenmeyenler (all_results'a girmemiş task'lar)
    denenen_kullanici_anahtarlari_isv = set(all_results_isveren.keys())
    for task in all_tasks_isveren:
        anahtar = f"[{task['sehir']}-{task['sube']}] {task['user1']}/{task['user2']}"
        if anahtar not in denenen_kullanici_anahtarlari_isv:
            df_row = task.get("original_row", [])
            if df_row:
                satir = df_row.copy()
                if len(satir) < 6: satir.extend([""] * (6 - len(satir)))
                satir[5] = "Henüz Denenmedi"
                hatalilar_isveren.append(satir)

    # --- EXCEL'E KAYDET (tracking_counter ile, üstüne yazmaz) ---
    if hatalilar_ebildirge:
        try:
            pd.DataFrame(hatalilar_ebildirge).to_excel(hatalilar_file_ebildirge, index=False, header=False)
            logger.info(f"E-Bildirge Hatalılar listesi dosyaya kaydedildi: {hatalilar_file_ebildirge}")
        except Exception as e:
            logger.error(f"E-Bildirge Hatalılar Excel yazma hatası: {e}")
            
    if hatalilar_isveren:
        try:
            pd.DataFrame(hatalilar_isveren).to_excel(hatalilar_file_isveren, index=False, header=False)
            logger.info(f"İşveren Hatalılar listesi dosyaya kaydedildi: {hatalilar_file_isveren}")
        except Exception as e:
            logger.error(f"İşveren Hatalılar Excel yazma hatası: {e}")

    logger.info(f"GENEL İŞLEM RAPORU -> Başarılı: {genel_basarili}, Kesin Hatalı ({MAX_TUR} Turda Da Yapılamayan): {len(hatalilar_ebildirge) + len(hatalilar_isveren)}")

    return {
        "total": toplam_firma_sayisi, 
        "success": genel_basarili, 
        "failed": len(hatalilar_ebildirge) + len(hatalilar_isveren),
        "audit_failed": 0
    }

def main():
    parser = argparse.ArgumentParser(description="SGK Otomasyon")
    parser.add_argument("--excel", required=True, help="Path to the Excel file")
    parser.add_argument("--period", required=True, help="Period (e.g., 2026-02)")
    parser.add_argument("--output", required=False, default=None, help="Output directory path")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    args = parser.parse_args()
    
    is_headless = args.headless if args.headless else HEADLESS
    
    run_automation(args.excel, args.period, is_headless=is_headless, output_dir=args.output)

if __name__ == "__main__":
    main()