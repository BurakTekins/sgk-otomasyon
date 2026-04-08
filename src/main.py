import argparse
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, List

import pandas as pd

from src.config import HEADLESS
from src import browser


def setup_logging() -> logging.Logger:
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    date_str = datetime.now().strftime("%Y%m%d")
    log_file = os.path.join(log_dir, f"sgk_{date_str}.log")
    
    logger = logging.getLogger("sgk_otomasyon")
    logger.setLevel(logging.INFO)
    
    # Avoid duplicate handlers if setup_logging is called multiple times
    if not logger.handlers:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_formatter = logging.Formatter('%(levelname)s: %(message)s')
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
        
    return logger


def main():
    parser = argparse.ArgumentParser(description="SGK Otomasyon")
    parser.add_argument("--excel", required=True, help="Path to the Excel file")
    parser.add_argument("--period", required=True, help="Period (e.g., 2025-03)")
    args = parser.parse_args()

    logger = setup_logging()
    
    logger.info(f"Starting execution for period: {args.period}")
    logger.info(f"Using Excel file: {args.excel}")

    # Parse Excel with pandas: columns are positional
    # B=username_part1, C=username_part2, D=system_password, E=workplace_password
    # Skip row 1 (city header row), data starts at row 2. (In pandas, skiprows=1 assumes row index 0 is skipped, making row 1 the header, so data starts at row 2)
    try:
        df = pd.read_excel(args.excel, header=None, skiprows=1)
    except Exception as e:
        logger.error(f"Failed to read Excel file: {e}")
        sys.exit(1)
        
    results: List[Dict[str, Any]] = []

    backoff_schedule = [5, 30, 120, 300]

    for index, row in df.iterrows():
        # Positional indices (0-indexed): B=1, C=2, D=3, E=4
        if len(row) <= 4:
            logger.warning(f"Skipping row {index + 2}: Not enough columns.")
            continue
            
        username_part1 = str(row[1]).strip()
        username_part2 = str(row[2]).strip()
        system_password = str(row[3]).strip()
        workplace_password = str(row[4]).strip()
        
        username_display = f"{username_part1}/{username_part2}"
        
        if pd.isna(row[1]) or not username_part1:
            continue

        logger.info(f"Processing account: {username_display}")
        
        status = "max_retry_exceeded"
        last_error = ""
        total_attempts = 0
        success = False
        
        # Max 5 attempts
        driver = browser.init_driver(HEADLESS)
        
        for attempt_num in range(1, 6):
            total_attempts = attempt_num
            logger.info(f"Account {username_display} - Attempt {attempt_num}/5")
            
            # Max 3 captcha retries per attempt
            captcha_fails = 0
            attempt_success = False
            
            while captcha_fails < 3:
                result = browser.login(driver, username_part1, username_part2, system_password, workplace_password)
                
                if result == "success":
                    status = "success"
                    last_error = ""
                    attempt_success = True
                    success = True
                    logger.info(f"Account {username_display} - Login successful!")
                    break
                    
                elif result == "captcha_fail":
                    captcha_fails += 1
                    logger.warning(f"Account {username_display} - Captcha failed ({captcha_fails}/3)")
                    last_error = "captcha_fail"
                    # Retry captcha immediately without applying backoff
                    continue
                    
                elif result == "site_error":
                    logger.warning(f"Account {username_display} - Site error.")
                    last_error = "site_error"
                    break
                    
                elif result == "unknown_error":
                    logger.error(f"Account {username_display} - Unknown error encountered.")
                    last_error = "unknown_error"
                    break

            if success:
                break
                
            # If we reached here without success, the attempt failed (either 3 captcha fails, site_error, or unknown_error)
            if attempt_num < 5:
                wait_time = backoff_schedule[attempt_num - 1]
                logger.info(f"Account {username_display} - Entering backoff: waiting {wait_time} seconds before attempt {attempt_num + 1}")
                time.sleep(wait_time)
            else:
                logger.error(f"Account {username_display} - Gave up after 5 failed attempts. Last error: {last_error}")
                
        driver.quit()

        results.append({
            "username": username_display,
            "status": status,
            "attempts": total_attempts,
            "last_error": last_error
        })
        
        if success:
            # move to next account immediately
            pass

    # After all accounts processed, print a clear summary to console
    print("\n--- Execution Summary ---")
    print(f"Total accounts   : {len(results)}")
    
    successful_accounts = [r for r in results if r["status"] == "success"]
    failed_accounts = [r for r in results if r["status"] != "success"]
    
    print(f"Successful       : {len(successful_accounts)}")
    print(f"Failed           : {len(failed_accounts)}")
    
    if failed_accounts:
        print("\nFailed Account Details:")
        for r in failed_accounts:
            print(f"  - {r['username']} (Reason: {r['last_error']}, Attempts: {r['attempts']})")

if __name__ == "__main__":
    main()
