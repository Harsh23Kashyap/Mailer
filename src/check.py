from seleniumbase import SB
from selenium.webdriver.common.keys import Keys
import time
import csv
import random
from datetime import datetime, timedelta
import config
from send_emails import build_email

EMAIL = config.SENDER_EMAIL
PASSWORD_EMAIL = config.PASSWORD_EMAIL


def login_gmail(sb) -> bool:
    """Log into Gmail using SeleniumBase and wait for manual OTP if needed."""
    sb.uc_open("https://accounts.google.com")
    time.sleep(2)

    sb.type("#identifierId", EMAIL)
    sb.click("#identifierNext")
    time.sleep(3)

    sb.wait_for_element("input[name='Passwd']", timeout=20)
    sb.type("input[name='Passwd']", PASSWORD_EMAIL)
    sb.click("#passwordNext")

    print("If prompted for OTP or verification, complete it now in the browser.")
    
    if config.AUTOMATIC_CONTINUE:
        print(f"Auto-continuing in {config.AUTOMATIC_CONTINUE_DELAY_SECONDS} seconds...")
        for i in range(config.AUTOMATIC_CONTINUE_DELAY_SECONDS, 0, -1):
            print(f"  Continuing in {i} seconds...", end='\r', flush=True)
            time.sleep(1)
        print("\n  ✅ Auto-continuing...")
    else:
        input("Press Enter here after you finish verification to continue...")

    time.sleep(3)
    current_url = sb.get_current_url()
    title = sb.get_page_title()

    if "myaccount.google.com" in current_url or "Gmail" in title:
        print("Login likely successful.")
        return True

    print("Login failed or additional verification required.")
    return False


def open_gmail_inbox(sb):
    """Open Gmail inbox and wait for it to be ready."""
    sb.uc_open("https://mail.google.com/mail/u/0/#inbox")
    sb.wait_for_element("div[role='button'][gh='cm']", timeout=30)


def scroll_inbox(sb):
    """Occasionally scroll the inbox to simulate human behavior."""
    try:
        sb.execute_script("window.scrollBy(0, 200);")
        time.sleep(random.uniform(0.5, 1.5))
    except Exception:
        pass


def find_and_type_to_field(sb, to_email: str):
    """Find the 'To' field using multiple strategies and type the email."""
    print("  📝 Looking for 'To' field...")
    
    print("  🔄 Trying JavaScript method for 'To' field...")
    try:
        js_code = """
        var inputs = document.querySelectorAll('input[aria-label="To recipients"]');
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].offsetParent !== null) {  // Check if visible
                inputs[i].focus();
                inputs[i].value = arguments[0];
                inputs[i].dispatchEvent(new Event('input', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code, to_email)
        if result:
            print("  ✅ JavaScript method succeeded for 'To' field")
            time.sleep(0.3)
            return True
        else:
            print("  ✗ JavaScript method found no visible 'To' field")
    except Exception as e:
        print(f"  ✗ JavaScript method failed: {str(e)[:50]}...")
    
    selectors = [
        "input[role='combobox'][aria-label='To recipients']",
        "input[aria-label='To recipients']",
        "input.agP.aFw[aria-label='To recipients']",
        "input[type='text'][aria-label='To recipients']",
        "input[role='combobox'][type='text'][aria-label='To recipients']",
        "input.agP[aria-label='To recipients']",
    ]
    
    print("  🔄 Trying selector fallbacks for 'To' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"  ⏳ Trying selector {idx}/{len(selectors)} for 'To' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"  ✓ Found 'To' field with selector {idx}")
            
            try:
                print("  🖱️  Clicking 'To' field to focus...")
                sb.click(selector)
                time.sleep(0.2)
            except Exception as e:
                print(f"  ⚠️  Could not click 'To' field (continuing anyway): {e}")
            
            print(f"  ⌨️  Typing email address: {to_email}")
            sb.type(selector, to_email)
            print("  ✅ Successfully filled 'To' field")
            return True
            
        except Exception as e:
            print(f"  ✗ Selector {idx} failed: {str(e)[:50]}...")
            continue
    
    print("  🔄 Trying final fallback: searching all inputs with 'To' in aria-label...")
    try:
        all_inputs = sb.find_elements("input[aria-label*='To']")
        for inp in all_inputs:
            try:
                if inp.is_displayed():
                    print("  🖱️  Clicking found input...")
                    inp.click()
                    time.sleep(0.2)
                    print(f"  ⌨️  Typing email: {to_email}")
                    inp.send_keys(to_email)
                    print("  ✅ Final fallback succeeded for 'To' field")
                    return True
            except Exception:
                continue
        print("  ✗ Final fallback found no usable input")
    except Exception as e:
        print(f"  ✗ Final fallback failed: {str(e)[:50]}...")
    
    raise Exception("Could not find or interact with 'To' field after trying all strategies")


def find_and_type_subject_field(sb, subject: str):
    """Find the 'Subject' field using multiple strategies and type the subject."""
    print("  📝 Looking for 'Subject' field...")
    
    print("  🔄 Trying JavaScript method for 'Subject' field...")
    try:
        js_code = """
        var inputs = document.querySelectorAll('input[name="subjectbox"]');
        if (inputs.length === 0) {
            inputs = document.querySelectorAll('input[aria-label*="Subject"]');
        }
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].offsetParent !== null) {  // Check if visible
                inputs[i].focus();
                inputs[i].value = arguments[0];
                inputs[i].dispatchEvent(new Event('input', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code, subject)
        if result:
            print("  ✅ JavaScript method succeeded for 'Subject' field")
            time.sleep(0.3)
            return True
        else:
            print("  ✗ JavaScript method found no visible 'Subject' field")
    except Exception as e:
        print(f"  ✗ JavaScript method failed: {str(e)[:50]}...")
    
    selectors = [
        "input[name='subjectbox'][aria-label='Subject']",
        "input.aoT[name='subjectbox']",
        "input[name='subjectbox']",
        "input.aoT[aria-label='Subject']",
        "input[aria-label='Subject']",
        "input[placeholder='Subject']",
        "input[placeholder*='Subject']",
        "input[type='text'][name='subjectbox']",
    ]
    
    print("  🔄 Trying selector fallbacks for 'Subject' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"  ⏳ Trying selector {idx}/{len(selectors)} for 'Subject' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"  ✓ Found 'Subject' field with selector {idx}")
            
            try:
                print("  🖱️  Clicking 'Subject' field to focus...")
                sb.click(selector)
                time.sleep(0.2)
            except Exception as e:
                print(f"  ⚠️  Could not click 'Subject' field (continuing anyway): {e}")
            
            print(f"  ⌨️  Typing subject: {subject[:50]}...")
            sb.type(selector, subject)
            print("  ✅ Successfully filled 'Subject' field")
            return True
            
        except Exception as e:
            print(f"  ✗ Selector {idx} failed: {str(e)[:50]}...")
            continue
    
    print("  🔄 Trying final fallback: searching all inputs for 'Subject'...")
    try:
        all_inputs = sb.find_elements("input")
        for inp in all_inputs:
            try:
                if inp.is_displayed():
                    placeholder = inp.get_attribute("placeholder") or ""
                    aria_label = inp.get_attribute("aria-label") or ""
                    name = inp.get_attribute("name") or ""
                    if "subject" in placeholder.lower() or "subject" in aria_label.lower() or "subjectbox" in name.lower():
                        print("  🖱️  Clicking found input...")
                        inp.click()
                        time.sleep(0.2)
                        print(f"  ⌨️  Typing subject: {subject[:50]}...")
                        inp.send_keys(subject)
                        print("  ✅ Final fallback succeeded for 'Subject' field")
                        return True
            except Exception:
                continue
        print("  ✗ Final fallback found no usable input")
    except Exception as e:
        print(f"  ✗ Final fallback failed: {str(e)[:50]}...")
    
    raise Exception("Could not find or interact with 'Subject' field after trying all strategies")


def find_and_type_body_field(sb, body: str):
    """Find the 'Body' field using multiple strategies and type the body."""
    print("  📝 Looking for 'Body' field...")
    
    print("  🔄 Trying JavaScript method for 'Body' field...")
    try:
        js_code = """
        var bodies = document.querySelectorAll('div[aria-label="Message Body"]');
        for (var i = 0; i < bodies.length; i++) {
            if (bodies[i].offsetParent !== null) {  // Check if visible
                bodies[i].focus();
                // Use innerText to preserve newlines properly
                bodies[i].innerText = arguments[0];
                // Trigger events so Gmail recognizes the change
                bodies[i].dispatchEvent(new Event('input', { bubbles: true }));
                bodies[i].dispatchEvent(new Event('change', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code, body)
        if result:
            print("  ✅ JavaScript method succeeded for 'Body' field (newlines preserved)")
            time.sleep(0.3)
            return True
        else:
            print("  ✗ JavaScript method found no visible 'Body' field")
    except Exception as e:
        print(f"  ✗ JavaScript method failed: {str(e)[:50]}...")
    
    selectors = [
        "div[aria-label='Message Body'][contenteditable='true'][role='textbox']",
        "div[g_editable='true'][contenteditable='true'][aria-label='Message Body']",
        "div[aria-label='Message Body'][contenteditable='true']",
        "div[aria-label='Message Body'][role='textbox']",
        "div[aria-label='Message Body']",
        "div[g_editable='true'][aria-label='Message Body']",
        "div.Am[aria-label='Message Body']",
        "div.editable[aria-label='Message Body']",
    ]
    
    print("  🔄 Trying selector fallbacks for 'Body' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"  ⏳ Trying selector {idx}/{len(selectors)} for 'Body' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"  ✓ Found 'Body' field with selector {idx}")
            
            try:
                print("  🖱️  Clicking 'Body' field to focus...")
                sb.click(selector)
                time.sleep(0.2)
            except Exception as e:
                print(f"  ⚠️  Could not click 'Body' field (continuing anyway): {e}")
            
            body_preview = body[:50] + "..." if len(body) > 50 else body
            print(f"  ⌨️  Typing body ({len(body)} chars): {body_preview}")
            
            try:
                element = sb.find_element(selector)
                sb.execute_script("""
                    var el = arguments[0];
                    el.focus();
                    el.innerText = arguments[1];
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                """, element, body)
                print("  ✅ Successfully filled 'Body' field with newlines preserved")
                return True
            except Exception as js_error:
                print(f"  ⚠️  JavaScript method failed, trying regular typing: {js_error}")
                element = sb.find_element(selector)
                for char in body:
                    if char == '\n':
                        element.send_keys(Keys.RETURN)
                    else:
                        element.send_keys(char)
                print("  ✅ Successfully filled 'Body' field (using character-by-character)")
                return True
            
        except Exception as e:
            print(f"  ✗ Selector {idx} failed: {str(e)[:50]}...")
            continue
    
    print("  🔄 Trying final fallback: searching all divs for 'Message Body'...")
    try:
        all_divs = sb.find_elements("div[aria-label*='Message Body']")
        for div in all_divs:
            try:
                if div.is_displayed():
                    print("  🖱️  Clicking found div...")
                    div.click()
                    time.sleep(0.2)
                    body_preview = body[:50] + "..." if len(body) > 50 else body
                    print(f"  ⌨️  Typing body ({len(body)} chars): {body_preview}")
                    try:
                        sb.execute_script("""
                            var el = arguments[0];
                            el.focus();
                            el.innerText = arguments[1];
                            el.dispatchEvent(new Event('input', { bubbles: true }));
                            el.dispatchEvent(new Event('change', { bubbles: true }));
                        """, div, body)
                        print("  ✅ Final fallback succeeded for 'Body' field (newlines preserved)")
                    except Exception:
                        for char in body:
                            if char == '\n':
                                div.send_keys(Keys.RETURN)
                            else:
                                div.send_keys(char)
                        print("  ✅ Final fallback succeeded for 'Body' field (character-by-character)")
                    return True
            except Exception:
                continue
        print("  ✗ Final fallback found no usable div")
    except Exception as e:
        print(f"  ✗ Final fallback failed: {str(e)[:50]}...")
    
    raise Exception("Could not find or interact with 'Body' field after trying all strategies")


def open_schedule_send(sb):
    """Open Schedule Send via Send button right-click. Returns True if successful."""
    print("  📅 Opening Schedule Send via Send button dropdown")

    send_btn_selectors = [
        "div[role='button'][data-tooltip^='Send']",
        "div[role='button'][aria-label^='Send']",
        "div.T-I.J-J5-Ji.aoO"
    ]

    send_btn = None
    for sel in send_btn_selectors:
        try:
            sb.wait_for_element_visible(sel, timeout=5)
            send_btn = sb.find_element(sel)
            break
        except:
            continue

    if not send_btn:
        print("  ❌ Send button not found")
        return False

    sb.execute_script("""
        var ev = new MouseEvent('contextmenu', { bubbles: true, cancelable: true });
        arguments[0].dispatchEvent(ev);
    """, send_btn)

    time.sleep(1)

    menu_items = sb.find_elements("div[role='menuitem']")
    for item in menu_items:
        text = (item.text or "").lower()
        if "schedule send" in text:
            item.click()
            print("  ✅ Schedule Send clicked")
            return True

    print("  ❌ Schedule Send not found in Send menu")
    return False


def set_schedule_date_time(sb, schedule_date: str, schedule_time: str):
    """Set the date and time in Gmail's schedule send dialog. Returns True if successful."""
    print(f"  📅 Setting schedule: {schedule_date} at {schedule_time}")
    
    try:
        time.sleep(1.5)
        
        print("  🔄 Looking for 'Select date and time' button...")
        select_date_time_clicked = False
        
        select_date_time_selectors = [
            "div.Aj",
            "div.Az.AM div.Aj",
            "div[role='menuitem'] div.Aj",
        ]
        
        try:
            all_divs = sb.find_elements("div")
            for div in all_divs:
                try:
                    if div.is_displayed():
                        text = div.text or ""
                        if "select date and time" in text.lower():
                            print(f"  ✓ Found 'Select date and time' button")
                            div.click()
                            time.sleep(1)  # Wait for date/time picker to open
                            print("  ✅ Clicked 'Select date and time' button")
                            select_date_time_clicked = True
                            break
                except Exception:
                    continue
        except Exception as e:
            print(f"  ✗ Text search failed: {str(e)[:50]}...")
        
        if not select_date_time_clicked:
            for idx, selector in enumerate(select_date_time_selectors, 1):
                try:
                    print(f"  ⏳ Trying selector {idx}/{len(select_date_time_selectors)} for 'Select date and time'...")
                    elements = sb.find_elements(selector)
                    for element in elements:
                        try:
                            if element.is_displayed():
                                text = element.text or ""
                                if "select date and time" in text.lower():
                                    print(f"  ✓ Found 'Select date and time' button with selector {idx}")
                                    element.click()
                                    time.sleep(1)
                                    print("  ✅ Clicked 'Select date and time' button")
                                    select_date_time_clicked = True
                                    break
                        except Exception:
                            continue
                    if select_date_time_clicked:
                        break
                except Exception:
                    continue
        
        if not select_date_time_clicked:
            print("  ⚠️  Could not find 'Select date and time' button, trying to proceed anyway...")
        
        time.sleep(0.5)
        
        try:
            if schedule_date:
                schedule_datetime = datetime.strptime(f"{schedule_date} {schedule_time}", "%Y-%m-%d %H:%M")
            else:
                today = datetime.now()
                schedule_datetime = datetime.strptime(f"{today.strftime('%Y-%m-%d')} {schedule_time}", "%Y-%m-%d %H:%M")
        except ValueError as e:
            print(f"  ❌ Invalid date/time format: {e}")
            return False
        
        print("  🔄 Looking for date input field...")
        date_selectors = [
            "input[type='text'][aria-label='Date']",
            "input.qdOxv-K0-wGMbrd[aria-label='Date']",
            "input[aria-label='Date']",
            "input[type='text'][aria-label*='Date']",
        ]
        
        date_set = False
        for idx, selector in enumerate(date_selectors, 1):
            try:
                print(f"  ⏳ Trying date selector {idx}/{len(date_selectors)}...")
                if sb.is_element_visible(selector, timeout=3):
                    date_input = sb.find_element(selector)
                    date_str = schedule_datetime.strftime("%d %B %Y")
                    print(f"  ⌨️  Setting date: {date_str}")
                    
                    date_input.click()
                    time.sleep(0.3)
                    date_input.clear()
                    time.sleep(0.2)
                    date_input.send_keys(date_str)
                    time.sleep(0.3)
                    
                    sb.execute_script("arguments[0].dispatchEvent(new Event('input', { bubbles: true }));", date_input)
                    sb.execute_script("arguments[0].dispatchEvent(new Event('change', { bubbles: true }));", date_input)
                    
                    date_set = True
                    print("  ✅ Date set successfully")
                    break
            except Exception as e:
                print(f"  ✗ Date selector {idx} failed: {str(e)[:50]}...")
                continue
        
        if not date_set:
            print("  ⚠️  Could not set date")
        
        time.sleep(0.5)
        
        print("  🔄 Looking for time input field...")
        time_selectors = [
            "input[type='text'][aria-label='Time']",
            "input.qdOxv-K0-wGMbrd[aria-label='Time']",
            "input[aria-label='Time']",
            "input[type='text'][aria-label*='Time']",
        ]
        
        time_set = False
        for idx, selector in enumerate(time_selectors, 1):
            try:
                print(f"  ⏳ Trying time selector {idx}/{len(time_selectors)}...")
                if sb.is_element_visible(selector, timeout=3):
                    time_input = sb.find_element(selector)
                    time_str = schedule_datetime.strftime("%H:%M")
                    print(f"  ⌨️  Setting time: {time_str}")
                    
                    time_input.click()
                    time.sleep(0.3)
                    time_input.clear()
                    time.sleep(0.2)
                    time_input.send_keys(time_str)
                    time.sleep(0.3)
                    
                    sb.execute_script("arguments[0].dispatchEvent(new Event('input', { bubbles: true }));", time_input)
                    sb.execute_script("arguments[0].dispatchEvent(new Event('change', { bubbles: true }));", time_input)
                    
                    time_set = True
                    print("  ✅ Time set successfully")
                    break
            except Exception as e:
                print(f"  ✗ Time selector {idx} failed: {str(e)[:50]}...")
                continue
        
        if not time_set:
            print("  ⚠️  Could not set time")
        
        time.sleep(0.5)
        
        print("  🔄 Looking for 'Schedule send' confirm button...")
        confirm_selectors = [
            "span[jsname='V67aGc'][class='mUIrbf-anl']",
            "span.mUIrbf-anl[jsname='V67aGc']",
            "span[jsname='V67aGc']",
            "span.mUIrbf-anl",
            "span.UTNHae[jsname='m9ZlFb']",
            "span.UTNHae",
        ]
        
        confirm_clicked = False
        for idx, selector in enumerate(confirm_selectors, 1):
            try:
                print(f"  ⏳ Trying confirm button selector {idx}/{len(confirm_selectors)}...")
                if sb.is_element_visible(selector, timeout=3):
                    confirm_btn = sb.find_element(selector)
                    print("  ✓ Found 'Schedule send' confirm button")
                    confirm_btn.click()
                    time.sleep(1)
                    print("  ✅ Clicked 'Schedule send' confirm button")
                    confirm_clicked = True
                    break
            except Exception as e:
                print(f"  ✗ Confirm button selector {idx} failed: {str(e)[:50]}...")
                continue
        
        if not confirm_clicked:
            print("  🔄 Trying fallback: searching for schedule send button by text...")
            try:
                all_buttons = sb.find_elements("span, div[role='button'], button")
                for btn in all_buttons:
                    try:
                        if btn.is_displayed():
                            text = btn.text or btn.get_attribute("aria-label") or ""
                            if "schedule" in text.lower() and "send" in text.lower():
                                print("  ✓ Found 'Schedule send' button by text")
                                btn.click()
                                time.sleep(1)
                                print("  ✅ Clicked 'Schedule send' button")
                                confirm_clicked = True
                                break
                    except Exception:
                        continue
            except Exception:
                pass
        
        if (date_set or time_set) and not confirm_clicked:
            print("  ⚠️  Could not find confirm button, trying Enter key...")
            try:
                sb.press_keys(Keys.TAB)
                time.sleep(0.2)
                sb.press_keys(Keys.RETURN)
                time.sleep(1)
                confirm_clicked = True
            except Exception:
                pass
        
        if confirm_clicked:
            print("  ✅ Schedule confirmed successfully")
            return True
        else:
            print("  ❌ Could not confirm schedule send")
            return False
        
    except Exception as e:
        print(f"  ❌ Exception setting schedule: {str(e)[:100]}...")
        import traceback
        traceback.print_exc()
        return False


def find_and_click_send_button(sb):
    """Find the 'Send' button using multiple strategies and click it. Returns True if successful."""
    print("  📝 Looking for 'Send' button...")
    
    print("  🔄 Trying JavaScript method for 'Send' button...")
    try:
        js_code = """
        var buttons = document.querySelectorAll('div[role="button"]');
        for (var i = 0; i < buttons.length; i++) {
            var btn = buttons[i];
            var tooltip = btn.getAttribute('data-tooltip') || '';
            var ariaLabel = btn.getAttribute('aria-label') || '';
            if (btn.offsetParent !== null && (tooltip.toLowerCase().includes('send') || ariaLabel.toLowerCase().includes('send'))) {
                btn.click();
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code)
        if result:
            print("  ✅ JavaScript method succeeded for 'Send' button")
            time.sleep(0.3)
            return True
        else:
            print("  ✗ JavaScript method found no 'Send' button")
    except Exception as e:
        print(f"  ✗ JavaScript method failed: {str(e)[:50]}...")
    
    selectors = [
        "div[role='button'][data-tooltip^='Send']",
        "div[role='button'][aria-label*='Send']",
        "div[role='button'][data-tooltip*='Send']",
        "div[aria-label='Send']",
        "div[role='button'][aria-label='Send']",
        "div.T-I.J-J5-Ji.aoO[role='button']",
    ]
    
    print("  🔄 Trying selector fallbacks for 'Send' button...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"  ⏳ Trying selector {idx}/{len(selectors)} for 'Send' button (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"  ✓ Found 'Send' button with selector {idx}")
            
            print("  🖱️  Clicking 'Send' button...")
            sb.click(selector)
            print("  ✅ Successfully clicked 'Send' button")
            return True
            
        except Exception as e:
            print(f"  ✗ Selector {idx} failed: {str(e)[:50]}...")
            continue
    
    print("  🔄 Trying final fallback: searching all buttons for 'Send'...")
    try:
        all_buttons = sb.find_elements("div[role='button']")
        for btn in all_buttons:
            try:
                if btn.is_displayed():
                    tooltip = btn.get_attribute("data-tooltip") or ""
                    aria_label = btn.get_attribute("aria-label") or ""
                    text = btn.text or ""
                    if "send" in tooltip.lower() or "send" in aria_label.lower() or "send" in text.lower():
                        print("  🖱️  Clicking found button...")
                        btn.click()
                        print("  ✅ Final fallback succeeded for 'Send' button")
                        return True
            except Exception:
                continue
        print("  ✗ Final fallback found no usable 'Send' button")
    except Exception as e:
        print(f"  ✗ Final fallback failed: {str(e)[:50]}...")
    
    print("  ❌ Could not find or click 'Send' button after trying all strategies")
    return False


def send_email_via_gmail_ui(sb, to_email: str, subject: str, body: str) -> bool:
    """Send a single email via the Gmail web UI with human-like delays. Returns True if Send button was clicked successfully."""
    print(f"\n📧 Starting email composition for: {to_email}")
    try:
        print("  🖱️  Clicking Compose button...")
        clicked = sb.click_if_visible("div[role='button'][gh='cm']")
        if not clicked:
            clicked = sb.click_if_visible("div.T-I.T-I-KE.L3[role='button']")
        if not clicked:
            print("  ⚠️  Primary Compose selectors failed, trying fallback...")
            sb.click("div[role='button'][gh='cm']")
        print("  ✓ Compose button clicked")

        wait_time = random.uniform(1, 2)
        print(f"  ⏳ Waiting {wait_time:.1f}s for compose window to open...")
        time.sleep(wait_time)

        find_and_type_to_field(sb, to_email)
        
        delay = random.uniform(config.FIELD_DELAY_MIN_SECONDS, config.FIELD_DELAY_MAX_SECONDS)
        print(f"  ⏳ Waiting {delay:.1f}s before filling Subject...")
        time.sleep(delay)
        
        find_and_type_subject_field(sb, subject)
        
        delay = random.uniform(config.BEFORE_BODY_DELAY_MIN_SECONDS, config.BEFORE_BODY_DELAY_MAX_SECONDS)
        print(f"  ⏳ Waiting {delay:.1f}s before filling Body (simulating reading subject)...")
        time.sleep(delay)
        
        find_and_type_body_field(sb, body)

        delay = random.uniform(config.BEFORE_SEND_DELAY_MIN_SECONDS, config.BEFORE_SEND_DELAY_MAX_SECONDS)
        print(f"  ⏳ Waiting {delay:.1f}s before clicking Send (simulating review)...")
        time.sleep(delay)
        
        # SCHEDULING LOGIC COMMENTED OUT - Not working right now
        # if config.ENABLE_SCHEDULING and (config.SCHEDULE_DATE or config.SCHEDULE_TIME):
        #     print("  📅 Scheduling is enabled - using Schedule send instead of immediate send")
        #     
        #     schedule_option_clicked = open_schedule_send(sb)
        #     
        #     if schedule_option_clicked:
        #         schedule_date = config.SCHEDULE_DATE
        #         schedule_time = config.SCHEDULE_TIME
        #         
        #         if not schedule_time:
        #             future_time = datetime.now() + timedelta(hours=1)
        #             schedule_time = future_time.strftime("%H:%M")
        #             print(f"  ⏰ No time specified, using default: {schedule_time}")
        #         
        #         if not schedule_date:
        #             schedule_date = datetime.now().strftime("%Y-%m-%d")
        #             print(f"  📅 No date specified, using today: {schedule_date}")
        #         
        #         schedule_success = set_schedule_date_time(sb, schedule_date, schedule_time)
        #         
        #         if schedule_success:
        #             wait_time = random.uniform(1, 2)
        #             print(f"  ⏳ Waiting {wait_time:.1f}s for schedule to be confirmed...")
        #             time.sleep(wait_time)
        #             print(f"  ✅ Email scheduled successfully for: {to_email} at {schedule_date} {schedule_time}\n")
        #             return True
        #         else:
        #             print(f"  ❌ Email scheduling failed - could not set date/time for: {to_email}\n")
        #             return False
        #     else:
        #         print(f"  ❌ Email scheduling failed - could not find Schedule send option for: {to_email}\n")
        #         return False
        #     else:
        #         print(f"  ❌ Email scheduling failed - could not find Schedule send option for: {to_email}\n")
        #         return False
        
        send_success = find_and_click_send_button(sb)
        if send_success:
            wait_time = random.uniform(1, 2)
            print(f"  ⏳ Waiting {wait_time:.1f}s for email to send...")
            time.sleep(wait_time)
            print(f"  ✅ Email composition completed successfully for: {to_email}\n")
            return True
        else:
            print(f"  ❌ Email composition failed - Send button not clicked for: {to_email}\n")
            return False
            
    except Exception as e:
        print(f"  ❌ Exception during email composition: {str(e)[:100]}...\n")
        return False


def main():
    """Mirror send_emails.py logic, but send via Gmail UI instead of SMTP."""
    csv_file = config.DATA_DIR / ("professors.csv" if config.MODE == "COLLEGE" else "jobs.csv")
    pending_log = config.LOGS_DIR / "pending.log"
    sent_log = config.LOGS_DIR / "sent.log"

    total_emails = 0
    sent_count = 0
    failed_count = 0
    skipped_count = 0

    with SB(uc=True, headed=True) as sb:  # headed=True so you can see and handle OTP
        if not login_gmail(sb):
            print("Stopping because Gmail login did not succeed.")
            time.sleep(5)
            return

        open_gmail_inbox(sb)

        with open(csv_file, newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            for i, row in enumerate(reader):
                name = row.get("name", "").strip()
                email = row.get("email", "").strip()
                total_emails += 1

                if not email or "@" not in email:
                    skipped_count += 1
                    print(f"⏭️  Skipped: {name or 'Unknown'} — email missing")
                    with open(pending_log, "a") as f:
                        f.write(f"{name or 'Unknown'} — email missing\n")
                    continue

                try:
                    if i > 0:
                        break_interval = random.randint(config.BREAK_AFTER_EMAILS_MIN, config.BREAK_AFTER_EMAILS_MAX)
                        if i % break_interval == 0:
                            break_duration = random.uniform(config.BREAK_DURATION_MIN_SECONDS, config.BREAK_DURATION_MAX_SECONDS)
                            print(f"⏸️  Taking a {break_duration:.1f}s break after {i} emails...")
                            time.sleep(break_duration)
                            
                            if random.random() < config.INBOX_SCROLL_PROBABILITY:
                                scroll_inbox(sb)

                    subject, body = build_email(row, i)
                    send_success = send_email_via_gmail_ui(sb, email, subject, body)
                    
                    if send_success:
                        sent_count += 1
                        # SCHEDULING LOGIC COMMENTED OUT
                        # if config.ENABLE_SCHEDULING and (config.SCHEDULE_DATE or config.SCHEDULE_TIME):
                        #     schedule_info = f" at {config.SCHEDULE_DATE or 'today'} {config.SCHEDULE_TIME or 'default time'}"
                        #     print(f"✅ Scheduled via Gmail UI: {name or 'Unknown'} ({email}){schedule_info}")
                        # else:
                        print(f"✅ Sent via Gmail UI: {name or 'Unknown'} ({email})")

                        with open(sent_log, "a") as f:
                            if config.MODE == "COLLEGE":
                                univ = row.get("university", "Unknown").strip()
                                f.write(f"{name},{email},{univ}\n")
                            else:
                                comp = row.get("company", "Unknown").strip()
                                role = row.get("role", "Unknown").strip()
                                f.write(f"{name},{email},{comp},{role}\n")
                    else:
                        failed_count += 1
                        print(f"❌ Failed via Gmail UI: {name} ({email}) — Send button not clicked")
                        with open(pending_log, "a") as f:
                            f.write(f"{name},{email},send_button_failed\n")

                    delay = random.uniform(config.SEND_DELAY_MIN_SECONDS, config.SEND_DELAY_MAX_SECONDS)
                    time.sleep(delay)
                    
                    if random.random() < config.INBOX_SCROLL_PROBABILITY:
                        scroll_inbox(sb)

                except Exception as e:
                    failed_count += 1
                    print(f"❌ Failed via Gmail UI: {name} ({email}) — {e}")
                    with open(pending_log, "a") as f:
                        f.write(f"{name},{email},error: {str(e)}\n")

        print("\n" + "="*60)
        print("📊 FINAL SUMMARY")
        print("="*60)
        print(f"Total emails processed: {total_emails}")
        print(f"✅ Successfully sent: {sent_count}")
        print(f"❌ Failed: {failed_count}")
        print(f"⏭️  Skipped (invalid email): {skipped_count}")
        print("="*60)
        
        summary_log = config.LOGS_DIR / "summary.log"
        with open(summary_log, "a") as f:
            f.write(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total: {total_emails} | Sent: {sent_count} | Failed: {failed_count} | Skipped: {skipped_count}\n")

        time.sleep(5)


if __name__ == "__main__":
    main()
