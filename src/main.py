import argparse
import logging
import os
import sys
import subprocess
import time
import random
import heapq
from collections import defaultdict
from datetime import datetime
from typing import Dict, Any, List

import pandas as pd
import shutil
import glob
import concurrent.futures
import threading

from src.config import HEADLESS, DOWNLOAD_DIR, TOR_EXECUTABLE
from src import browser_isveren
from src import browser as browser_ebildirge

tor_process = None

def start_tor(logger=None):
    global tor_process
    tor_path = TOR_EXECUTABLE
    if os.path.exists(tor_path):
        tor_process = subprocess.Popen(
            [tor_path, "--SocksPort", "9050"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(10)  # Tor bağlantı kurana kadar bekle (5 saniyede yetişemeyip ERR_PROXY_CONNECTION_FAILED verebiliyor)
        if tor_process.poll() is not None:
            if logger:
                logger.error("Tor başlatılırken hemen kapandı! Proxy çalışmıyor olabilir (Port 9050 takılı kalmış olabilir).")
        else:
            if logger:
                logger.info("Tor başlatıldı.")
    else:
        if logger:
            logger.warning(f"Tor binary bulunamadı ({tor_path}), proxy olmadan devam ediliyor.")

def stop_tor(logger=None):
    global tor_process
    if tor_process:
        try:
            tor_process.terminate()
            tor_process.wait(timeout=3)
        except:
            tor_process.kill()
        tor_process = None
        if logger:
            logger.info("Tor durduruldu.")
            
    # Açık kalan "zombi" Tor süreçleri 9050 portunu işgal edemesin diye işletim sistemine temizlik emri verelim
    try:
        os.system("killall -9 tor 2>/dev/null")
    except:
        pass

def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger, visible_lock=None, file_move_lock=None, error_state=None, error_callback=None, tracking_file=None):
    if stop_event and stop_event.is_set():
        return {
            "username": f"[{task_dict['sehir']}-{task_dict['sube']}] {task_dict['user1']}/{task_dict['user2']}",
            "status": "stopped",
            "attempts": 0,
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

    temp_dl_dir = os.path.join(ana_dizin, "temp", f"dl_{guncel_sehir}_{mevcut_sube_adi.replace('/', '_')}_{username_part1}")
    os.makedirs(temp_dl_dir, exist_ok=True)

    logger.info(f"--- Görev Başlatılıyor: {username_display} ---")

    # Görünür tarayıcı sınırlaması (Aynı anda sadece 1 adet)
    task_is_headless = True
    if is_headless:
        task_is_headless = True
    else:
        if visible_lock is not None and visible_lock.acquire(blocking=False):
            task_is_headless = False
        else:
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

    status = "max_retry_exceeded"
    last_error = ""
    total_attempts = 0
    success = False
    backoff_schedule = [5, 10, 15, 30]
    current_ip = "Bilinmiyor"

    try:
        for attempt_num in range(1, 6):
            if stop_event and stop_event.is_set(): break
            if not ensure_driver_alive(): break
            
            # Her denemeden önce, eski başarısız indirmelerden kalan kalıntıları temizle (Çift dosyaları önler)
            try:
                for f_name in os.listdir(temp_dl_dir):
                    f_path = os.path.join(temp_dl_dir, f_name)
                    if os.path.isfile(f_path):
                        os.remove(f_path)
                    elif os.path.isdir(f_path):
                        shutil.rmtree(f_path)
            except Exception as e:
                pass

            try: 
                drv.delete_all_cookies()
                drv.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
            except: pass

            current_ip = "Bilinmiyor"
            try:
                drv.get("https://api.ipify.org")
                import re
                src = drv.page_source
                matches = re.findall(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", src)
                if matches:
                    current_ip = matches[0]
                    logger.info(f"[{username_display}] 🌐 Mevcut Tarayıcı (Tor) IP Adresi: {current_ip}")
            except: pass

            total_attempts = attempt_num
            
            def run_module(driver_instance, mod, label):
                fails = 0
                while fails < 3:
                    if stop_event and stop_event.is_set(): 
                        return "stopped"
                        
                    logger.info(f"[{username_display}] {label} sistemine giriş deneniyor... Deneme: {attempt_num}/5")
                    res = mod.login(driver_instance, username_part1, username_part2, system_password, workplace_password, is_captcha_retry=(fails > 0))
                    if res == "success":
                        logger.info(f"[{username_display}] {label} sistemine girildi! İndirme başlatılıyor...")
                        dl = mod.download_documents(driver_instance, period, logger, username_display, download_dir=temp_dl_dir)
                        return dl # success, no_data, error
                    elif res == "captcha_fail":
                        fails += 1
                        time.sleep(3)
                        continue
                    else:
                        return res # site_error, unknown_error
                return "captcha_fail"

            try:
                # Sadece E-Bildirge sayfası (İşveren atlandı)
                ebildirge_res = run_module(drv, browser_ebildirge, "E-BİLDİRGE")
                
                if ebildirge_res in ("success", "no_data"):
                    success = True
                    if ebildirge_res == "no_data":
                        status = "no_data"
                        last_error = "Belge bulunamadı"
                        logger.warning(f"[{username_display}] E-Bildirge sisteminde belge bulunamadı, Hatalı listesine eklenecek.")
                    else:
                        status = "success"
                        last_error = ""
                        logger.info(f"[{username_display}] E-BİLDİRGE TAMAMLANDI. PDF'ler Taşınıyor...")
                            
                    # CRDOWNLOAD KONTROLÜ: Taşıma öncesinde inmesi devam eden dosya var mı emin ol
                    wait_for_crdownload = 0
                    while glob.glob(os.path.join(temp_dl_dir, "*.crdownload*")) and wait_for_crdownload < 15:
                        logger.info(f"[{username_display}] .crdownload uzantılı inen dosyalar var, taşıma için bekleniyor...")
                        time.sleep(1)
                        wait_for_crdownload += 1

                    pdf_files = glob.glob(os.path.join(temp_dl_dir, "*.pdf"))
                    for pdf_file in pdf_files:
                        dosya_adi = os.path.basename(pdf_file)
                        
                        # Sadece İndirilen Asgari Destek veya Asgari Ücret Destek belgelerini ortak klasöre koy
                        if "AsgariDestek" in dosya_adi or "Asgari_Ucret_Destegi" in dosya_adi:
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
                            # MüfredatKartı, TahakkukFişi ve HizmetFişi gibi diğer TÜM evraklar BİZZAT firmanın kendi klasörüne gidecek
                            hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                            
                            if file_move_lock: file_move_lock.acquire()
                            try:
                                # Aynı isimde bir dosya varsa (örn: MufredatKarti.pdf), üzerine yazmak yerine yanına numara ekleyerek taşı
                                hedef = os.path.join(hedef_dizin, dosya_adi)
                                counter = 1
                                while os.path.exists(hedef):
                                    gen_ad = f"{dosya_adi.replace('.pdf', '')}_{counter}.pdf"
                                    hedef = os.path.join(hedef_dizin, gen_ad)
                                    counter += 1
                                shutil.move(pdf_file, hedef)
                            finally:
                                if file_move_lock: file_move_lock.release()
                
                elif ebildirge_res == "captcha_fail":
                    last_error = "Birçok kez Captcha Hatası"
                    status = "site_error"
                elif ebildirge_res in ("site_error", "unknown_error", "waf_error"):
                    last_error = ebildirge_res
                    if ebildirge_res == "waf_error": status = "waf_error"
                else:
                    last_error = "download_failed"
                    status = "download_error"
            except Exception as e:
                logger.error(f"Sistem çalıştırılırken hata: {e}")
                last_error = "unknown_error"

            if success: break
            if last_error == "waf_error":
                logger.warning(f"[{username_display}] WAF (Anti-Bot) engeli tespit edildi, bu şifre atlanıyor ve hata olarak kaydediliyor.")
                break
            
            if attempt_num < 5:
                time.sleep(backoff_schedule[attempt_num - 1])

        # Başarıyla tamamlandıysa mühür dosyasını oluştur
        # DİKKAT: "no_data" durumlarında mühür ALINMAYACAK (gerektiğinde sonraki çalışmada tekrar denebilsin)
        if success and status == "success":
            muhur_yolu = task_dict.get("muhur_yolu")
            if muhur_yolu:
                try:
                    open(muhur_yolu, 'w').close()
                except Exception as e:
                    logger.error(f"[{username_display}] Mühür dosyası oluşturulamadı: {e}")

    finally:
        try:
            if drv: drv.quit()
        except: pass
        
        if not task_is_headless and visible_lock is not None:
            try: visible_lock.release()
            except: pass
        
        try: shutil.rmtree(temp_dl_dir, ignore_errors=True)
        except: pass

    # Error state management
    if error_state is not None:
        with error_state["lock"]:
            if status in ("success", "no_data"):
                error_state["consecutive_fails"] = 0
                error_state["consecutive_waf"] = 0
            elif status == "waf_error":
                error_state["consecutive_waf"] += 1
                if error_state["consecutive_waf"] >= 3:
                    msg = "Üst üste 3 kez WAF hatası alındı, SGK sisteminde sorun olabilir. Sistem durduruluyor!"
                    logger.critical(msg)
                    if error_callback:
                        error_callback(msg)
                    if stop_event:
                        stop_event.set()
            elif last_error in ("site_error", "unknown_error", "max_retry_exceeded", "download_failed"):
                error_state["consecutive_fails"] += 1
                error_state["consecutive_waf"] = 0
                if error_state["consecutive_fails"] >= 5:
                    msg = "Üst üste 5 sunucu hatası alındı, sistem durduruluyor!"
                    logger.critical(msg)
                    if error_callback:
                        error_callback(msg)
                    if stop_event:
                        stop_event.set()

    # Anlık Canlı Kayıt (Spam / WAF Takibi için, Süre ölçümü ile)
    import openpyxl
    if tracking_file is None:
        tracking_file = os.path.join(ana_dizin, f"Canli_Islem_Kaydi_{period}_1.xlsx")

    if file_move_lock:
        with file_move_lock:
            try:
                task_end_time = datetime.now()
                diff_sec = (task_end_time - task_start_time).total_seconds()
                mins, secs = divmod(int(diff_sec), 60)
                gecen_sure = f"{mins}dk {secs}sn"

                baslangic_str = task_start_time.strftime("%d-%m-%Y %H:%M:%S")
                bitis_str = task_end_time.strftime("%d-%m-%Y %H:%M:%S")

                if status == "success": durum = "✅ Başarılı"
                elif status == "no_data": durum = "✅ Belge Yok"
                elif status == "waf_error": durum = "❌ WAF Hatası"
                elif status == "stopped": durum = "❌ Durduruldu"
                else: durum = f"❌ {last_error}" if last_error else "❌ Hata"
                
                if os.path.exists(tracking_file):
                    wb = openpyxl.load_workbook(tracking_file)
                    ws = wb.active
                else:
                    wb = openpyxl.Workbook()
                    ws = wb.active
                    ws.append(["Başlangıç Zamanı", "Bitiş Zamanı", "Geçen Süre", "B_Sütunu", "C_Sütunu", "IP Adresi", "Durum"])
                
                ws.append([baslangic_str, bitis_str, gecen_sure, username_part1, username_part2, current_ip, durum])
                
                # Sütun genişliklerini ayarla (opsiyonel ama daha iyi görünüm için)
                for col in ["A", "B", "C", "D", "E", "F", "G"]:
                    ws.column_dimensions[col].width = 20
                    
                wb.save(tracking_file)
            except Exception as e:
                logger.error(f"Excel Log Hatası: {e}")

    # ===== Her işlem (firma) sonrasında IP adresini sıfırlama işlemi =====
    if not (stop_event and stop_event.is_set()):
        logger.info(f"[{username_display}] İşlem bitti. Yeni firma için Tor IP adresi yenileniyor (5sn)...")
        stop_tor(logger=None)
        start_tor(logger=None)

    return {
        "username": username_display,
        "status": status,
        "attempts": total_attempts,
        "last_error": last_error,
        "original_row": task_dict.get("original_row", []),
        "muhur_yolu": task_dict.get("muhur_yolu"),
        "sehir": guncel_sehir,
        "sube": mevcut_sube_adi,
        "user1": username_part1
    }

def setup_logging() -> logging.Logger:
    import sys
    from datetime import timedelta
    
    # 1. EXE UYUMU: Çalışan dosyanın gerçek konumunu bul
    if getattr(sys, 'frozen', False):
        # Uygulama .exe olarak çalışıyorsa, exe'nin yanına "logs" açar
        base_dir = os.path.dirname(sys.executable)
    else:
        # Geliştirici ortamındaysa (script), src klasörünün bir üstüne açar
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    log_dir = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)

    # 2. RETENTION (TEMİZLİK) MEKANİZMASI: 60 günden eski logları sil (Disk şişmesin)
    try:
        otuz_gun_once = datetime.now() - timedelta(days=60)
        for root, dirs, files in os.walk(log_dir):
            for file in files:
                if file.startswith("sgk_") and file.endswith(".log"):
                    dosya_yolu = os.path.join(root, file)
                    # Dosyanın oluşturulma/değiştirilme tarihine bak
                    dosya_zamani = datetime.fromtimestamp(os.path.getctime(dosya_yolu))
                    if dosya_zamani < otuz_gun_once:
                        os.remove(dosya_yolu)
    except Exception:
        pass # Temizlikte oluşacak geçici bir izin hatası ana sistemi durdurmasın

    # 3. GÜNLÜK LOG DOSYASI OLUŞTURMA
    date_str = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"sgk_{date_str}.log")

    logger = logging.getLogger("sgk_otomasyon")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        # Formatın içine satır numarası ve fonksiyon adı da ekleyebilirsin ama bu hali temiz
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(console_handler)

    return logger

def reorder_tasks_with_max_heap(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aynı firmaya/kullanıcıya ait şifreleri üst üste denememek ve WAF/Spam banını 
    engellemek için listeyi en başa frekansı en yüksek eleman gelecek şekilde harmanlar."""
    if not tasks:
        return []
    
    # 1. Gruplama: Sadece Ana Kullanıcı Adına (B sütunu / user1) göre yapıyoruz
    user_tasks = defaultdict(list)
    for t in tasks:
        uniq_key = t['user1']  # C sütununu karıştırmıyoruz, ana filtre B sütunu!
        user_tasks[uniq_key].append(t)
        
    # 2. Max Heap (Python'un min heap mantığıyla çalışması için adeti eksi yapıyoruz)
    heap = []
    for key, task_list in user_tasks.items():
        heapq.heappush(heap, (-len(task_list), key))
        
    safe_tasks = []
    waiting_count = 0
    waiting_key = None
    
    # 3. Ana Döngü
    while heap:
        neg_count, current_key = heapq.heappop(heap)
        count = -neg_count
        
        # Bu gruptan 1 adet görev alıp güvenli listeye ekliyoruz
        current_task = user_tasks[current_key].pop(0)
        safe_tasks.append(current_task)
        
        # Eğer önceki turdan kuyrukta bekleyen (cooldown) bir firma varsa onu heap'e sokalım (artık eklenebilir durumda)
        if waiting_count > 0:
            heapq.heappush(heap, (-waiting_count, waiting_key))
            
        # Elimizden 1 adet görev çıktığı için sayısı 1 azaltılır
        count -= 1
        
        # Şimdi işlem yaptığımız firmayı 1 tur beklemeye (cooldown'a) alalım ki üst üste gelmesin
        waiting_key = current_key
        waiting_count = count
        
    # Matematiksel olarak %100 harmanlanamayan (birbiri içine sığmayan) dosyalar kuyruk boşaldıktan sonra sona yığılır
    while waiting_count > 0:
        current_task = user_tasks[waiting_key].pop(0)
        safe_tasks.append(current_task)
        waiting_count -= 1
        
    return safe_tasks

def run_automation(excel_path: str, period: str, gui_handler: logging.Handler = None, stop_event: threading.Event = None, is_headless: bool = True, output_dir: str = None, progress_callback=None, error_callback=None):
    if stop_event is None:
        stop_event = threading.Event()
        
    logger = setup_logging()
    if gui_handler and gui_handler not in logger.handlers:
        gui_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(gui_handler)

    start_tor(logger)

    logger.info(f"İşlem başlatılıyor... Dönem: {period}")
    logger.info(f"Kullanılacak Excel Dosyası: {excel_path}")

    try:
        df = pd.read_excel(excel_path, header=None, dtype=str)
        df = df.fillna("") # Boş değerleri nan yerine boş string yapar
    except Exception as e:
        logger.error(f"Excel dosyası okunamadı (Hata: {e})")
        if error_callback:
            error_callback(f"Excel dosyası okunamadı (Hata: {e})")
        stop_tor(logger)
        return

    results: List[Dict[str, Any]] = []
    backoff_schedule = [5, 30, 120, 300]

    tasks = []
    guncel_sehir = "Bilinmeyen_Sehir"
    from src.config import BASE_DIR
    ana_dizin = output_dir if output_dir else str(BASE_DIR)

    checkpoints_dir = os.path.join(ana_dizin, "checkpoints")
    os.makedirs(checkpoints_dir, exist_ok=True)

    skipped_count = 0
    for index, row in df.iterrows():
        if len(row) <= 4:
            logger.warning(f"Excel satır {index + 2} atlanıyor: Eksik veya hatalı veri (Yeterli sütun yok).")
            continue

        mevcut_sube_adi = str(row[0]).strip()
        if mevcut_sube_adi.endswith('.0'): mevcut_sube_adi = mevcut_sube_adi[:-2]

        if (not str(row[1]).strip() or str(row[1]).strip() == "nan") and (mevcut_sube_adi and mevcut_sube_adi != "nan"):
            guncel_sehir = mevcut_sube_adi
            logger.info(f"==> Yeni Şehir Tespit Edildi: {guncel_sehir}")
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

        ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
        sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)
        
        safe_sehir = str(guncel_sehir).replace('/', '_').replace('\\', '_')
        safe_sube = str(mevcut_sube_adi).replace('/', '_').replace('\\', '_')
        muhur_yolu = os.path.join(checkpoints_dir, f"tamamlandi_{safe_sehir}_{safe_sube}_{username_part1}_{period}")

        # Atlama (Checkpoint) Mantığı
        if os.path.exists(muhur_yolu):
            logger.info(f"[{guncel_sehir}-{mevcut_sube_adi}] Zaten tamamlanmış, atlanıyor...")
            skipped_count += 1
            continue

        tasks.append({
            "sehir": guncel_sehir,
            "sube": mevcut_sube_adi,
            "user1": username_part1,
            "user2": username_part2,
            "sys_pass": system_password,
            "work_pass": workplace_password,
            "original_row": row.values.tolist(),
            "muhur_yolu": muhur_yolu
        })

    # WAF Bank/Spam riskini aza indirmek üzere, aynı firmanın şifreleri tek sıra işlememesin diye harmanlama:
    tasks = reorder_tasks_with_max_heap(tasks)

    logger.info(f"Hafızaya alınan toplam görev sayısı: {len(tasks)} (Daha önce başarıyla tamamlanıp atlanan: {skipped_count})")
    
    if len(tasks) == 0:
        logger.info("Tüm liste zaten başarıyla tamamlanmış veya liste boş! Çıkılıyor.")
        if progress_callback:
            progress_callback(0, 0, skipped_count, 0)
        return {"total": skipped_count, "success": skipped_count, "failed": 0, "audit_failed": 0}
    
    visible_lock = threading.Lock()
    file_move_lock = threading.Lock()
    error_state = {"consecutive_fails": 0, "consecutive_waf": 0, "lock": threading.Lock()}
    
    error_labels_map = {
        "site_error": "SGK Sitesi / Şifre Hatası",
        "unknown_error": "Bilinmeyen Hata / Çökme",
        "waf_error": "SGK Anti-Bot (WAF) Engeli",
        "max_retry_exceeded": "5 Deneme Hakkı Tükendi",
        "captcha_fail": "Sürekli Captcha Hatası",
        "download_failed": "İndirme Zaman Aşımı",
        "no_data": "İki sistemde de belge bulunamadı"
    }

    # Kullanıcı her başlattığında üzerine yazmak yerine Canli_Islem_Kaydi_1.xlsx benzeri kayıt isimleri oluşturalım
    tracking_counter = 1
    while os.path.exists(os.path.join(ana_dizin, f"Canli_Islem_Kaydi_{period}_{tracking_counter}.xlsx")):
        tracking_counter += 1
    tracking_file = os.path.join(ana_dizin, f"Canli_Islem_Kaydi_{period}_{tracking_counter}.xlsx")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger, visible_lock, file_move_lock, error_state, error_callback, tracking_file): t for t in tasks}
        completed_count = 0
        total_count = len(tasks)
        success_so_far = 0
        fail_so_far = 0
        
        if progress_callback:
            progress_callback(completed_count, total_count, success_so_far, fail_so_far)

        for future in concurrent.futures.as_completed(futures):
            try:
                res = future.result()
                results.append(res)
                
                # İnsancıl hata isimlendirmesi
                if res["last_error"] in error_labels_map:
                    res["last_error"] = error_labels_map[res["last_error"]]
                    
                completed_count += 1
                res["_was_success"] = (res["status"] == "success")
                if res["status"] == "success":
                    success_so_far += 1
                else:
                    fail_so_far += 1

                if progress_callback:
                    progress_callback(completed_count, total_count, success_so_far, fail_so_far)

            except Exception as e:
                logger.error(f"Görev sırasında beklenmeyen bir Thread hatası oluştu: {e}", exc_info=True)
                completed_count += 1
                fail_so_far += 1
                if progress_callback:
                    progress_callback(completed_count, total_count, success_so_far, fail_so_far)

    logger.info("--------------------")
    logger.info(f"Yüklenen Toplam Hesap Sayısı: {len(results)}")

    logger.info("Fiziksel dosya denetimi yapılıyor...")
    gercek_basarili_sayisi = 0
    audit_failed_count = 0
    for r in results:
        if r["status"] == "success": # no_data logları da mühür gerektirmeyeceği için çıkarıldı
            guncel_sehir = r["sehir"]
            mevcut_sube_adi = r["sube"]
            username_part1 = r["user1"]
            
            safe_sehir = str(guncel_sehir).replace('/', '_').replace('\\', '_')
            safe_sube = str(mevcut_sube_adi).replace('/', '_').replace('\\', '_')
            muhur_yolu = os.path.join(checkpoints_dir, f"tamamlandi_{safe_sehir}_{safe_sube}_{username_part1}_{period}")
            
            if os.path.exists(muhur_yolu):
                gercek_basarili_sayisi += 1
            else:
                logger.warning(f"[{r['username']}] Beklenen mühür dosyası bulunamadı! Başarısız listesine aktarılıyor.")
                r["status"] = "audit_failed"
                r["last_error"] = error_labels_map.get("missing_checkpoint_file", "Fiziksel Mühür Eksik")
                audit_failed_count += 1
                
                # GUI Raporu için sayıları geriye doğru düzelt (sadece önceden success sayıldıysa)
                if r.get("_was_success", False):
                    success_so_far -= 1
                    fail_so_far += 1
                    if progress_callback:
                        progress_callback(completed_count, total_count, success_so_far, fail_so_far)

    logger.info(f"Mutabakat tamamlandı: {gercek_basarili_sayisi} gerçek başarılı dosya bulundu.")

    successful = [r for r in results if r["status"] == "success"]
    failed     = [r for r in results if r["status"] != "success"]
    
    logger.info(f"Tamamlanan İşlem         : {len(successful)}")
    logger.info(f"Hata Veren/Olmayan İşlem : {len(failed)}")

    if failed:
        logger.warning("\n--- Başarısız Olan Müşteriler ---")
        for r in failed:
            logger.warning(f" > {r['username']} (Hata Sebebi: {r['last_error']}, Deneme Sayısı: {r['attempts']})")    
            
        # AJANIN YANLIŞLIKLA SİLDİĞİ EXCEL KODU GERİ EKLENDİ
        try:
            failed_rows = []
            
            # Başarısızları "Şehir" adına göre grupla (Orijinal giriş Excel'i ile aynı formatta basmak için)
            by_city = {}
            for f in failed:
                sehir = f.get("sehir", "Bilinmeyen_Sehir")
                by_city.setdefault(sehir, []).append(f)
                
            for sehir, items in by_city.items():
                # Tıpkı yüklenen Excel'deki gibi Şehir adını tek bir satıra başlık olarak yaz (Sütunlar sola kaysın)
                failed_rows.append([sehir, "", "", "", ""])
                for item in items:
                    row = list(item.get("original_row", []))
                    # Müşteri hatanın ne olduğunu da en sonda (sağda) görebilmeli
                    padded_row = row + [""] * max(0, 5 - len(row))
                    padded_row.append(item.get("last_error", ""))
                    failed_rows.append(padded_row)
                    
            failed_df = pd.DataFrame(failed_rows)
            fail_excel_path = os.path.join(ana_dizin, f"Basarisiz_Olanlar_{period}.xlsx")
            failed_df.to_excel(fail_excel_path, index=False, header=False)
            logger.info(f"Başarısız işlemler (Orijinal formatında) {fail_excel_path} dosyasına kaydedildi.")
        except Exception as e:
            logger.error(f"Başarısız işlemler Excel'e kaydedilemedi: {e}")

    stop_tor(logger)
    return {
        "total": len(results),
        "success": gercek_basarili_sayisi,
        "failed": len(failed),
        "audit_failed": audit_failed_count
    }

def main():
    parser = argparse.ArgumentParser(description="SGK Otomasyon")
    parser.add_argument("--excel", required=True, help="Path to the Excel file")
    parser.add_argument("--period", required=True, help="Period (e.g., 2026-02)")
    parser.add_argument("--output", required=False, default=None, help="Output directory path")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    args = parser.parse_args()
    
    # CLI argümanı verildiyse onu kullan, verilmediyse config.HEADLESS değerini kullan.
    is_headless = args.headless if args.headless else HEADLESS
    
    run_automation(args.excel, args.period, is_headless=is_headless, output_dir=args.output)

if __name__ == "__main__":
    main()