import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Since we confirmed "Yeni sekmeye geçildi" printed, the new tab IS opening (likely via javascript `window.open` rather than a form `<form target=_blank>`).
# AND since it opened, the Chrome 147 Javascript context drop BUG REAPPEARED because we reverted the `driver.get()` hack earlier!
# The `NoneType object has no attribute is_displayed` occurs inside `element_to_be_clickable` exactly because when undetected_chromedriver executes the Javascript query behind `find_element` or its checks, the context is broken, returning None and crashing Python.
# We MUST use the driver.get(driver.current_url) CDP re-attach hack!

injection = """        import time
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            logger.info(f"[{username_display}] Yeni sekmeye geçildi.")
            
            # Chrome 147 YAMASI: URL'nin oturmasını bekleyip sayfayı 'soft refresh' yapıyoruz
            # ki kopan 'Runtime.evaluate' Javascript köprüsü tekrar kurulsun!
            for _ in range(20):
                curr = driver.current_url
                if curr and "about:blank" not in curr:
                    break
                time.sleep(0.2)
            try:
                if "about:blank" not in driver.current_url:
                    driver.get(driver.current_url)
            except Exception:
                pass
            driver.maximize_window()
        else:"""

text = re.sub(r'        if len\(driver\.window_handles\) > 1:.*?\n        else:', injection, text, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

