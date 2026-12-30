import base64
import os
import re
import uuid
from pathlib import Path

import httpx
import pytest
from selenium.common.exceptions import ElementClickInterceptedException
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
TOKEN = os.environ.get("API_TOKEN")


def click_visible(driver: webdriver.Chrome, element, label: str) -> None:
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center'});", element)
    try:
        element.click()
    except ElementClickInterceptedException:
        print(f"Native click intercepted for {label}; using DOM click fallback.")
        driver.execute_script("arguments[0].click();", element)


def save_full_page_screenshot(driver: webdriver.Chrome, destination: Path) -> None:
    """Capture the whole page so the header and booking status are both visible."""
    driver.execute_script("window.scrollTo({top: 0, left: 0, behavior: 'instant'});")
    WebDriverWait(driver, 5).until(lambda browser: browser.execute_script("return window.scrollY") == 0)
    try:
        metrics = driver.execute_cdp_cmd("Page.getLayoutMetrics", {})
        size = metrics.get("cssContentSize") or metrics["contentSize"]
        image = driver.execute_cdp_cmd(
            "Page.captureScreenshot",
            {
                "format": "png",
                "fromSurface": True,
                "captureBeyondViewport": True,
                "clip": {
                    "x": 0,
                    "y": 0,
                    "width": size["width"],
                    "height": size["height"],
                    "scale": 1,
                },
            },
        )
        destination.write_bytes(base64.b64decode(image["data"]))
    except Exception:
        # Keep a visible top-of-page screenshot if the browser lacks CDP support.
        driver.save_screenshot(str(destination))


@pytest.mark.browser
def test_visible_browser_booking_and_cancellation() -> None:
    if not TOKEN:
        pytest.fail("Set API_TOKEN before the browser test.")

    evidence = Path(os.environ.get("EVIDENCE_DIR", "docs/security-evidence/manual-browser"))
    evidence.mkdir(parents=True, exist_ok=True)
    driver = webdriver.Chrome()
    wait = WebDriverWait(driver, 20)
    seat_id = None
    event_id = 1
    cancelled = False
    user_id = f"selenium-{uuid.uuid4().hex[:10]}"

    try:
        driver.maximize_window()
        driver.get(f"{BASE_URL}/")
        wait.until(EC.visibility_of_element_located((By.ID, "seatGrid")))
        wait.until(lambda browser: browser.find_elements(By.CSS_SELECTOR, "#seatGrid button.seat"))
        save_full_page_screenshot(driver, evidence / "browser-page-loaded.png")

        token_input = driver.find_element(By.ID, "apiToken")
        driver.execute_script("arguments[0].type = 'password'", token_input)
        token_input.send_keys(TOKEN)
        user_input = driver.find_element(By.ID, "userId")
        user_input.clear()
        user_input.send_keys(user_id)

        available = wait.until(
            lambda browser: next(
                (element for element in browser.find_elements(By.CSS_SELECTOR, "#seatGrid button.seat")
                 if "available" in (element.get_attribute("aria-label") or "")),
                None,
            )
        )
        if available is None:
            pytest.skip("No available seat is shown in the browser seat grid.")
        seat_label = available.get_attribute("aria-label").split()[0]
        click_visible(driver, available, "available seat")
        selected_text = driver.find_element(By.ID, "selectedSeat").get_attribute("value") or ""
        match = re.search(r"\(ID (\d+)\)", selected_text)
        if not match:
            pytest.fail(f"Could not read selected seat ID from the UI: {selected_text}")
        seat_id = int(match.group(1))
        book_button = wait.until(EC.element_to_be_clickable((By.ID, "bookBtn")))
        click_visible(driver, book_button, "book button")
        wait.until(EC.text_to_be_present_in_element((By.ID, "notice"), "booked"))
        save_full_page_screenshot(driver, evidence / "browser-booking-success.png")

        booked_button = wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, f'#seatGrid button.seat.booked[aria-label^="{seat_label} "]')
            )
        )
        click_visible(driver, booked_button, "booked seat")
        wait.until(EC.alert_is_present()).accept()
        wait.until(EC.text_to_be_present_in_element((By.ID, "notice"), "released back to available"))
        wait.until(
            lambda browser: browser.execute_script(
                "return Array.from(document.querySelectorAll('#seatGrid button.seat'))"
                ".some(element => element.getAttribute('aria-label') === arguments[0] + ' available')",
                seat_label,
            )
        )
        cancelled = True
        save_full_page_screenshot(driver, evidence / "browser-cancellation-success.png")
        print(f"Visible Chrome booking/cancellation passed for seat_id={seat_id}.")
        print(f"Screenshots: {evidence}")
    except BaseException:
        failure_path = evidence / "browser-failure.png"
        try:
            if driver.session_id:
                save_full_page_screenshot(driver, failure_path)
                print(f"Failure screenshot: {failure_path}")
        except Exception as screenshot_error:
            print(f"Could not save failure screenshot: {screenshot_error}")
        raise
    finally:
        if not cancelled and seat_id is not None:
            try:
                httpx.post(
                    f"{BASE_URL}/api/tickets/cancel",
                    headers={"Authorization": f"Bearer {TOKEN}"},
                    json={"event_id": event_id, "seat_id": seat_id},
                    timeout=10,
                )
            except Exception:
                pass
        driver.quit()
