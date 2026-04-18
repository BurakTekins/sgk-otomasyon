import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Only inject a soft-refresh after window switch
tab_logic = """        import time
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
            
            # CHROME 147 FIX: Wait for about:blank to disappear, then soft-refresh
            for _ in range(15):
                try:
                    if driver.current_url != "about:blank":
                        break
                except:
                    pass
                time.sleep(0.5)
            
            try:
                if driver.current_url != "about:blank":
                    driver.get(driver.current_url)
            except:
                pass
                
            driver.maximize_window()
        else:"""

text = re.sub(r'        if len\(driver\.window_handles\) > 1:.*?\n        else:', tab_logic, text, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

print("Original code preserved. Only Tab-Refresh fix applied.")
