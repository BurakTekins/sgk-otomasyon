import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Add a wait for the current_url to stop being about:blank in the new tab
tab_logic = """        import time
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
            
            # Wait until it's not about:blank
            for _ in range(10):
                if "about:blank" not in driver.current_url:
                    break
                time.sleep(0.5)

            # Re-attach CDP for Chrome 147 bug
            try:
                if driver.current_url and "about:blank" not in driver.current_url:
                    driver.get(driver.current_url)
            except Exception as e:
                pass
                
            driver.maximize_window()
        else:"""

text = re.sub(r'        if len\(driver\.window_handles\) > 1:.*?\n        else:', tab_logic, text, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)
