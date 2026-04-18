import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Restore JS clicks specifically for the menus since JS clicks bypass StaleElementReferenceException in most cases!
# Wait, if JS clicks work, THEN WHY did they crash? Because they crashed ONLY if the window context was broken.
# BUT we reverted everything to "Yeni sekmede açılıyordu ve çalışıyordu" in your previous feedback. The Stale error ONLY appeared AFTER we replaced JS clicks with native clicks!
# Native clicks DO crash on Stale Elements, whereas `execute_script("arguments[0].click()")` handles it perfectly!
# So to bypass Chrome 147 bug WITHOUT removing execute_script...
# The problem with execute_script is passing Stale elements into the arguments array.
# The ULTIMATE FIX is finding the element IN javascript!
# driver.execute_script("document.getElementById('menuForm:anaMenu1subItem0').click();")

fix_isveren = """        # Tıklanabilirlik yerine doğrudan DOM'da var olmasını bekliyoruz
        isveren_menu = wait.until(EC.presence_of_element_located((By.XPATH, "//a[@href='#' and normalize-space()='İŞVEREN']")))
        
        # Olası mouse/koordinat kaymalarını veya başka bir elementin üstüne binmesini es geçmek için
        # SADECE Javascript ile tıklama yapıyoruz. Bu, animasyona takılmadan kesin hedef vurur.
        driver.execute_script("arguments[0].click();", isveren_menu)"""

fix_mufredat = """        mufredat_menu = wait.until(EC.presence_of_element_located((By.ID, "menuForm:anaMenu1subItem0")))
        driver.execute_script("arguments[0].click();", mufredat_menu)"""

# Also revert other button clicks back to JS
import os
os.system("git checkout src/browser_isveren.py")
