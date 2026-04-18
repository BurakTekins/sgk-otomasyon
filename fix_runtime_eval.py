import sys
import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    content = f.read()

# Instead of execute_script("return document.readyState"), handle the exception gracefully
# Or better, in download_documents, after switching to the new window, we grab its url
# and load it completely in the main window so we don't use the defective popup tab.

fix_tab = """        # 1. Pop-up penceresine geçiş (SGK yeni sekmede açar)
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
            
            # CHROME 147 YAMASI: Yeni açılan pop-up sekmelerinde 'Runtime.evaluate' kayboluyor.
            # Bunu çözmek için o sekmedeki linki alıp tarayıcıya "normal" bir linkmiş gibi tekrar yükletiyoruz.
            try:
                current_url_for_fix = driver.current_url
                driver.get(current_url_for_fix)
            except Exception:
                pass
                
            driver.maximize_window()
        else:"""

content = re.sub(r'        # 1\. Pop-up penceresine geçiş.*?\n        else:', fix_tab, content, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(content)
print("browser_isveren.py patched successfully for Chrome 147 Runtime.evaluate issue.")
