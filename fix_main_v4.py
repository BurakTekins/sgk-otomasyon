with open("src/main.py", "r") as f:
    text = f.read()

# Replace tasks dict appending to add checkpoint check
text = text.replace(
    '''        ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
        sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)''',
    '''        ortak_klasor = os.path.join(ana_dizin, guncel_sehir, "6661 ASGARİ ÜCRET DESTEĞİ")
        sube_klasor = os.path.join(ana_dizin, guncel_sehir, mevcut_sube_adi)
        
        muhur_adi = f".tamamlandi_{period}"
        hedef_klasor = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
        muhur_yolu = os.path.join(hedef_klasor, muhur_adi)
        
        if os.path.exists(muhur_yolu):
            logger.info(f"[{guncel_sehir}-{mevcut_sube_adi}] Zaten tamamlanmış, atlanıyor...")
            continue
'''
)

# Add marker creation before finally in process_single_task
text = text.replace(
    '''            if success: break
            if attempt_num < 5:
                time.sleep(backoff_schedule[attempt_num - 1])''',
    '''            if success: break
            if attempt_num < 5:
                time.sleep(backoff_schedule[attempt_num - 1])

        # Başarıyla tamamlandıysa mühür dosyasını oluştur
        if success and status in ("success", "success_no_data"):
            muhur_adi = f".tamamlandi_{period}"
            hedef_klasor = sube_klasor if mevcut_sube_adi and mevcut_sube_adi != "nan" else ortak_klasor
            muhur_yolu = os.path.join(hedef_klasor, muhur_adi)
            try:
                open(muhur_yolu, 'w').close()
            except Exception as e:
                logger.error(f"[{username_display}] Mühür dosyası oluşturulamadı: {e}")'''
)

# Add final cleanup
text = text.replace(
    '''    logger.info("--------------------")
    logger.info(f"Yüklenen Toplam Hesap Sayısı: {len(results)}")''',
    '''    logger.info("--------------------")
    logger.info(f"Yüklenen Toplam Hesap Sayısı: {len(results)}")
    
    # Tüm işlemler bitince mühürleri temizle
    logger.info("Mühür dosyaları (Checkpoint) temizleniyor...")
    muhur_adi = f".tamamlandi_{period}"
    for root, dirs, files in os.walk(ana_dizin):
        for file in files:
            if file == muhur_adi:
                try:
                    os.remove(os.path.join(root, file))
                except:
                    pass'''
)

with open("src/main.py", "w") as f:
    f.write(text)

