with open("src/main.py", "r") as f:
    text = f.read()

text = text.replace(
    "def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger):",
    "def process_single_task(task_dict, ana_dizin, period, stop_event, is_headless, logger, visible_lock=None):"
)

text = text.replace(
    '''    logger.info(f"--- Görev Başlatılıyor: {username_display} ---")

    drv = None''',
    '''    logger.info(f"--- Görev Başlatılıyor: {username_display} ---")

    # Görünür tarayıcı sınırlaması (Aynı anda sadece 1 adet)
    task_is_headless = True
    if is_headless:
        task_is_headless = True
    else:
        if visible_lock is not None and visible_lock.acquire(blocking=False):
            task_is_headless = False
        else:
            task_is_headless = True

    drv = None'''
)

text = text.replace(
    "drv = browser.init_driver(is_headless, download_dir=temp_dl_dir)",
    "drv = browser.init_driver(task_is_headless, download_dir=temp_dl_dir)"
)

text = text.replace(
    '''    finally:
        try:
            if drv: drv.quit()
        except: pass
        
        try: shutil.rmtree(temp_dl_dir, ignore_errors=True)''',
    '''    finally:
        try:
            if drv: drv.quit()
        except: pass
        
        if not task_is_headless and visible_lock is not None:
            try: visible_lock.release()
            except: pass
        
        try: shutil.rmtree(temp_dl_dir, ignore_errors=True)'''
)

text = text.replace(
    '''    logger.info(f"Hafızaya alınan toplam görev sayısı: {len(tasks)}")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger): t for t in tasks}''',
    '''    logger.info(f"Hafızaya alınan toplam görev sayısı: {len(tasks)}")
    
    visible_lock = threading.Lock()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(process_single_task, t, ana_dizin, period, stop_event, is_headless, logger, visible_lock): t for t in tasks}'''
)

with open("src/main.py", "w") as f:
    f.write(text)

