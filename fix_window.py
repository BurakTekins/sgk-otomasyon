with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

import re

# Remove the broken CDP re-attach logic since we don't open new tabs anymore!
# We just go straight to: if len > 1 switch, else pass.
tab_logic_v3 = """        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
        else:
            logger.info(f"[{username_display}] Tek sekmede kalındı (target=_blank kaldırıldı).")"""

text = re.sub(r'        if len\(driver\.window_handles\) > 1:.*?\n        else:\n            logger\.info\(f"\[\{username_display\}\] Tek sekme bulundu\."\)', tab_logic_v3, text, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

