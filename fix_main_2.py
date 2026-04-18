import re

with open("temp_main.py", "r") as f:
    text = f.read()

# I will write the python AST or properly find locations.
start_str = "    logger.info(f\"Tarayıcı mekanizması hazırlanıyor"
end_str = "    logger.info(\"--------------------\")"

idx_start = text.find(start_str)
idx_end = text.find(end_str)

if idx_start == -1 or idx_end == -1:
    print("Not found")

before_loop = text[:idx_start]
after_loop = text[idx_end:]

single_task_code = """
import os
import glob
import shutil
import time
import concurrent.futures

def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger):
    guncel_sehir = task_dict["sehir"]
    mevcut_sube_adi = task_dict["sube"]
    username_part1 = task_dict["user1"]
    username_part2 = task_dict["user2"]
    system_password = task_dict["sys_pass"]
    workplace_password = task_dict["work_pass"]
    username_display = f"[{guncel_sehir}-{mevcut_sube_adi}] {username_part1}/{username_part2}"

    ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
    sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)
    
    os.makedirs(ortak_klasor, exist_ok=True)
    if mevcut_sube_adi and mevcut_sube_adi != "nan":
        os.makedirs(sube_klasor, exist_ok=True)

    temp_dl_dir = os.path.join(ana_dizin, "temp", f"dl_{guncel_sehir}_{mevcut_sube_adi.replace('/', '_')}_{username_part1}")
    os.makedirs(temp_dl_dir, exist_ok=True)

    logger.info(f"--- Görev Başlatılıyor: {username_display} ---")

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
                drv = browser.init_driver(is_headless, download_dir=temp_dl_dir)
                return True
            except Exception as e:
                logger.error(f"[{username_display}] Tarayıcı açılamadı, tekrar deneniyor ({i}/3)...")
                time.sleep(2)
        return False

    status = "max_retry_exceeded"
    last_error = ""
    total_attempts = 0
    success = False
    backoff_schedule = [5, 30, 120, 300]

    try:
        for attempt_num in range(1, 6):
            if stop_event and stop_event.is_set(): break
            if not ensure_driver_alive(): break
            
            try: drv.delete_all_cookies()
            except: pass

            total_attempts = attempt_num
            logger.info(f"[{username_display}] Sisteme giriş deneniyor... Deneme: {attempt_num}/5")
            
            captcha_fails = 0
            while captcha_fails < 3:
                is_retry = (captcha_fails > 0)
                result = browser.login(drv, username_part1, username_part2, system_password, workplace_password, is_captcha_retry=is_retry)
                
                if result == "success":
                    logger.info(f"[{username_display}] Sisteme giriş yapıldı! Belgeler aranıyor...")
                    dl_result = browser.download_documents(drv, period, logger, username_display, download_dir=temp_dl_dir)
                    
                    if dl_result == "success":
                        status = "success"
                        last_error = ""
                        success = True
                        logger.info(f"[{username_display}] PDF Belgeleri BAŞARIYLA İNDİRİLDİ.")

                        pdf_files = glob.glob(os.path.join(temp_dl_dir, "*.pdf"))
                        for pdf_file in pdf_files:
                            dosya_adi = os.path.basename(pdf_file)
                            if "AsgariDestek" in dosya_adi:
                                yeni_ad = f"{mevcut_sube_adi}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else dosya_adi
                                hedef = os.path.join(ortak_klasor, yeni_ad)
                                counter = 1
                                while os.path.exists(hedef):
                                    yeni_ad_farkli = f"{mevcut_sube_adi}_{counter}.pdf" if mevcut_sube_adi and mevcut_sube_adi != "nan" else f"{dosya_adi.replace('.pdf', '')}_{counter}.pdf"
                                    hedef = os.path.join(ortak_klasor, yeni_ad_farkli)
                                    counter += 1
                                shutil.move(pdf_file, hedef)
                            elif any(kalip in dosya_adi for kalip in ["MufredatKarti", "SGK_TahakkukFisi", "SGK_HizmetFisi"]):
                                hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                                shutil.move(pdf_file, os.path.join(hedef_dizin, dosya_adi))
                            else:
                                hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                                shutil.move(pdf_file, os.path.join(hedef_dizin, dosya_adi))
                        break
                    elif dl_result == "no_data":
                        status = "success_no_data"
                        last_error = "no_data_for_period"
                        success = True
                        break
                    else:
                        status = "download_error"
                        last_error = "download_failed"
                        success = True
                        break
                elif result == "captcha_fail":
                    captcha_fails += 1
                    time.sleep(3)
                    continue
                elif result == "site_error":
                    last_error = "site_error"
                    break
                elif result == "unknown_error":
                    last_error = "unknown_error"
                    break

            if success: break
            if attempt_num < 5:
                time.sleep(backoff_schedule[attempt_num - 1])

    finally:
        try:
            if drv: drv.quit()
        except: pass
        
        try: shutil.rmtree(temp_dl_dir, ignore_errors=True)
        except: pass

    return {
        "username": username_display,
        "status": status,
        "attempts": total_attempts,
        "last_error": last_error
    }
"""

task_builder = """    tasks = []
    guncel_sehir = "Bilinmeyen_Sehir"
    ana_dizin = output_dir if output_dir else os.path.dirname(os.path.dirname(__file__))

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

        tasks.append({
            "sehir": guncel_sehir,
            "sube": mevcut_sube_adi,
            "user1": username_part1,
            "user2": username_part2,
            "sys_pass": system_password,
            "work_pass": workplace_password
        })

    logger.info(f"Hafızaya alınan toplam görev sayısı: {len(tasks)}")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger): t for t in tasks}
        for future in concurrent.futures.as_completed(futures):
            try:
                res = future.result()
                results.append(res)
            except Exception as e:
                logger.error(f"Görev sırasında hata oluştu: {e}")

"""

new_text = text.replace("from src.config import HEADLESS, DOWNLOAD_DIR", "from src.config import HEADLESS, DOWNLOAD_DIR\n" + single_task_code)
new_text = new_text[:new_text.find(start_str)] + task_builder + text[idx_end:]

with open("src/main.py", "w") as f:
    f.write(new_text)

