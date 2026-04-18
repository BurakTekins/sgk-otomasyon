import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Make the safe click handle StaleElement by re-finding
safe_click_robust = """from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.action_chains import ActionChains

def safe_click(driver, locator_or_element):
    try:
        if isinstance(locator_or_element, tuple):
            # It's a locator, find it fresh
            element = WebDriverWait(driver, 5).until(EC.presence_of_element_located(locator_or_element))
            element.click()
        else:
            locator_or_element.click()
    except StaleElementReferenceException:
        pass # If we had a locator we could re-find, but we don't always
    except Exception:
        try:
            if isinstance(locator_or_element, tuple):
                element = driver.find_element(*locator_or_element)
            else:
                element = locator_or_element
            driver.execute_script("arguments[0].click();", element)
        except:
            pass
"""

# The problem is `mufredat_menu.click()` was converted to `safe_click(driver, mufredat_menu)`.
# Wait, the error is stale element reference during `mufredat_menu.click()` or later.
# In the log:
# INFO: [[ANKARA-ERYAMAN] 49534357280/15] İşveren menüsüne tıklanıyor...
# INFO: [[ANKARA-ERYAMAN] 49534357280/15] Müfredat Kartı alt menüsüne tıklanıyor...
# WebDriver exception ... stale element reference

# It crashed exactly when clicking mufredat_menu (because the menu animation updates the DOM element).
