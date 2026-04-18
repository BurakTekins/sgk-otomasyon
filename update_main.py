import re

with open("src/main.py", "r", encoding="utf-8") as f:
    content = f.read()

# 1. Update imports
content = content.replace("from src import browser_isveren as browser", 
                          "from src import browser_isveren\nfrom src import browser as browser_ebildirge")

# 2. Update ensure_driver_alive inside `process_single_task`
content = content.replace("drv = browser.init_driver(task_is_headless, download_dir=temp_dl_dir)", 
                          "drv = browser_isveren.init_driver(task_is_headless, download_dir=temp_dl_dir)")

# 3. We will completely rewrite the attempt block cleanly from `total_attempts = attempt_num` down to `if success: break`
# Let's extract the block to replace.

start_marker = "            total_attempts = attempt_num\n"
end_marker = "            if success: break\n"

# wait, we need to find the exact indices
start_idx = content.find(start_marker)
end_idx = content.find(end_marker) + len(end_marker)

replacement = """            total_attempts = attempt_num
            
            def run_module(mod, label):
                fails = 0
                while fails < 3:
                    logger.info(f"[{username_display}] {label} sistemine giriş deneniyor... Deneme: {attempt_num}/5")
                    res = mod.login(drv, username_part1, username_part2, system_password, workplace_password, is_captcha_retry=(fails > 0))
                    if res == "success":
                        logger.info(f"[{username_display}] {label} sistemine girildi! İndirme başlatılıyor...")
                        dl = mod.download_documents(drv, period, logger, username_display, download_dir=temp_dl_dir)
                        return dl # success, no_data, error
                    elif res == "captcha_fail":
                        fails += 1
                        time.sleep(3)
                        continue
                    else:
                        return res # site_error, unknown_error
                return "captcha_fail"

            try:
                # Önce İşveren sayfası
                isveren_res = run_module(browser_isveren, "İŞVEREN")
                
                # Başarılı ise aradaki sekmeleri/sayfaları sıfırlayıp E-Bildirge'ye geç
                if isveren_res in ("success", "no_data"):
                    # E-Bildirge geçişi öncesi kısa mola
                    time.sleep(2)
                    ebildirge_res = run_module(browser_ebildirge, "E-BİLDİRGE")
                    
                    if ebildirge_res in ("success", "no_data"):
                        success = True
                        status = "success" if (isveren_res == "success" or ebildirge_res == "success") else "success_no_data"
                        last_error = ""
                        logger.info(f"[{username_display}] HER İKİ SİSTEM DE TAMAMLANDI. PDF'ler Taşınıyor...")
                        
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
                            else:
                                hedef_dizin = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
                                shutil.move(pdf_file, os.path.join(hedef_dizin, dosya_adi))
                    
                    elif ebildirge_res == "captcha_fail":
                        last_error = "Birçok kez Captcha Hatası"
                        status = "site_error"
                    elif ebildirge_res in ("site_error", "unknown_error"):
                        last_error = ebildirge_res
                    else:
                        last_error = "download_failed"
                        status = "download_error"
                else:
                    if isveren_res == "captcha_fail":
                        last_error = "Birçok kez Captcha Hatası"
                        status = "site_error"
                    elif isveren_res in ("site_error", "unknown_error"):
                        last_error = isveren_res
                    else:
                        last_error = "download_failed"
                        status = "download_error"
            except Exception as e:
                logger.error(f"İkili sistem çalıştırılırken hata: {e}")
                last_error = "unknown_error"

            if success: break
"""

content = content[:start_idx] + replacement + content[end_idx:]

with open("src/main.py", "w", encoding="utf-8") as f:
    f.write(content)

