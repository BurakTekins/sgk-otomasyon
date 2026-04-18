with open("src/main.py", "r") as f:
    text = f.read()

# Replace process_single_task signature
text = text.replace(
    '''def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger, visible_lock=None):''',
    '''def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger, visible_lock=None, error_state=None):'''
)

# Replace tasks dict appending
text = text.replace(
    '''        tasks.append({
            "sehir": guncel_sehir,
            "sube": mevcut_sube_adi,
            "user1": username_part1,
            "user2": username_part2,
            "sys_pass": system_password,
            "work_pass": workplace_password
        })''',
    '''        tasks.append({
            "sehir": guncel_sehir,
            "sube": mevcut_sube_adi,
            "user1": username_part1,
            "user2": username_part2,
            "sys_pass": system_password,
            "work_pass": workplace_password,
            "original_row": row.values.tolist()
        })'''
)

text = text.replace(
    '''    return {
        "username": username_display,
        "status": status,
        "attempts": total_attempts,
        "last_error": last_error
    }''',
    '''    
    # Error state management
    if error_state is not None:
        with error_state["lock"]:
            if status in ("success", "success_no_data"):
                error_state["consecutive_fails"] = 0
            elif last_error in ("site_error", "unknown_error", "max_retry_exceeded", "download_failed"):
                error_state["consecutive_fails"] += 1
                if error_state["consecutive_fails"] >= 5:
                    logger.critical("Üst üste 5 sunucu hatası alındı, sistem durduruluyor!")
                    if stop_event:
                        stop_event.set()
                        
    return {
        "username": username_display,
        "status": status,
        "attempts": total_attempts,
        "last_error": last_error,
        "original_row": task_dict.get("original_row", [])
    }'''
)

text = text.replace(
    '''    visible_lock = threading.Lock()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger, visible_lock): t for t in tasks}''',
    '''    visible_lock = threading.Lock()
    error_state = {"consecutive_fails": 0, "lock": threading.Lock()}
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger, visible_lock, error_state): t for t in tasks}'''
)

text = text.replace(
    '''    try:
        if drv is not None:
            drv.quit()
    except:
        pass''',
    '''    try:
        if drv is not None:
            drv.quit()
    except:
        pass

    if failed:
        try:
            failed_df = pd.DataFrame([f["original_row"] for f in failed])
            fail_excel_path = os.path.join(ana_dizin, f"Basarisiz_Olanlar_{period}.xlsx")
            failed_df.to_excel(fail_excel_path, index=False, header=False)
            logger.info(f"Başarısız işlemler {fail_excel_path} dosyasına kaydedildi.")
        except Exception as e:
            logger.error(f"Başarısız işlemler Excel'e kaydedilemedi: {e}")'''
)

with open("src/main.py", "w") as f:
    f.write(text)

