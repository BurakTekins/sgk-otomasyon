import os

# 1. Update version_main in browser.py and browser_isveren.py
for fpath in ["src/browser.py", "src/browser_isveren.py"]:
    with open(fpath, "r") as f:
        content = f.read()
        
    content = content.replace(
        "driver = uc.Chrome(options=options, headless=headless, version_main=146)",
        "driver = uc.Chrome(options=options, headless=headless)"
    )
    
    # 2. Update _check_and_solve_waf in browser.py
    if "browser.py" in fpath or "browser_isveren.py" in fpath:
        old_waf = '''def _check_and_solve_waf(driver: uc.Chrome) -> bool:
    """SGK'nın aşırı sorgularda fırlattığı WAF (Anti-Bot) ekranını kontrol eder ve çözer."""
    source = driver.page_source.lower()
    if "human visitor" not in source and "support id" not in source:
        return False
        
    print("\\n" + "!"*50)
    print("🛡️ SGK Anti-Bot (WAF) duvarı tespit edildi!")
    print("⚠️ DİKKAT: 'CHAMPION_V2' yapay zeka modelimiz SADECE yeşil renkli SGK şifrelerine")
    print("özel eğitilmiştir. Bu sayfadaki gri/siyah ve karmaşık formattaki resmi (DrBawP vb.)")
    print("hayatında hiç görmediği için sürekli 'C2C' gibi ezber kelimeler sallayacaktır.")
    print("👉 Lütfen açık olan tarayıcıdan WAF kodunu ELLE girip 'Submit' butonuna basın.")
    input("✅ Sayfa açıldıktan sonra buraya gelip ENTER tuşuna basın... ")
    print("!"*50 + "\\n")
    return True'''

        new_waf = '''def _check_and_solve_waf(driver: uc.Chrome) -> bool:
    """SGK'nın fırlattığı WAF (Anti-Bot) ekranını veya beklenmedik sayfaları kontrol eder."""
    source = driver.page_source.lower()
    if "human visitor" not in source and "support id" not in source:
        return False
        
    # Eğer WAF varsa sistemi kilitletmek yerine doğrudan hata fırlat!
    raise Exception("Kritik Hata: SGK Anti-Bot (WAF) duvarı tespit edildi! İşlem güvenli şekilde iptal ediliyor.")'''
        
        content = content.replace(old_waf, new_waf)
        
    with open(fpath, "w") as f:
        f.write(content)

# 3. Update main.py Excel Try/Catch
with open("src/main.py", "r") as f:
    main_content = f.read()

old_try = '''    try:
        df = pd.read_excel(excel_path, header=None, skiprows=1, dtype=str)
        df = df.fillna("") # Boş değerleri nan yerine boş string yapar
    except Exception as e:
        logger.error(f"Excel dosyası okunamadı (Hata: {e})")
        return'''

new_try = '''    try:
        df = pd.read_excel(excel_path, header=None, dtype=str)
        df = df.fillna("") # Boş değerleri nan yerine boş string yapar
    except PermissionError:
        logger.critical("KRİTİK HATA: Excel dosyası şu an açık! Lütfen Excel'i kapatıp işlemi tekrar başlatın.")
        return
    except Exception as e:
        logger.error(f"Excel dosyası okunamadı. Dosyanın kapalı ve formati uygun olduğundan emin olun. (Hata: {e})")
        return'''

main_content = main_content.replace(old_try, new_try)

with open("src/main.py", "w") as f:
    f.write(main_content)

