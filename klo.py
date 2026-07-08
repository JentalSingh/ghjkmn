"""
Roots Community Health - Contact Form (XHR Intercept + Proxy Rotation)
URL: https://rootscommunityhealth.org/contact/
PDF: qb-faqs-hub-2026-is-quickbooks-enterPriZe-supp_rt-going-away-or-phasing-out.pdf
"""

import time
import json
import os
import re
import random
import requests
from pathlib import Path
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ============================================================
# CONFIGURATION
# ============================================================
BASE_DIR = Path(__file__).resolve().parent
TARGET_URL = "https://rootscommunityhealth.org/contact/"
PDF_NAME = "qb-faqs-hub-2026-is-quickbooks-enterPriZe-supp_rt-going-away-or-phasing-out.pdf"
PDF_PATH = BASE_DIR / "input_pdfs" / PDF_NAME
SITE_BASE = "https://rootscommunityhealth.org"
PROXY_FILE = BASE_DIR / "proxies.txt"  # Proxy list file

# Format: host:port:username:password (one per line)
# Example: 38.154.191.183:8760:xgxowcgc:h6r17blc86s8

# ============================================================
# PROXY FUNCTIONS
# ============================================================
def load_proxies():
    """Load proxies from file"""
    proxies = []
    if PROXY_FILE.exists():
        with open(PROXY_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    proxies.append(line)
        print(f"✅ Loaded {len(proxies)} proxies from {PROXY_FILE}")
    else:
        print(f"⚠️ Proxy file not found: {PROXY_FILE}")
        print(f"   Create {PROXY_FILE} with format: host:port:username:password")
    return proxies

def parse_proxy(proxy_str):
    """Parse proxy string to config"""
    proxy_str = proxy_str.replace('http://', '').replace('https://', '')
    parts = proxy_str.split(':')
    if len(parts) == 4:
        host, port, username, password = parts
        return {
            "host": host,
            "port": int(port),
            "username": username,
            "password": password,
            "label": f"{host}:{port}",
            "requests": {
                "http": f"http://{username}:{password}@{host}:{port}",
                "https": f"http://{username}:{password}@{host}:{port}",
            }
        }
    return None

def test_proxy(proxy_config):
    """Test if proxy is working"""
    try:
        proxy_url = proxy_config["requests"]["http"]
        test_proxies = {"http": proxy_url, "https": proxy_url}
        response = requests.get("https://api.ipify.org?format=json", proxies=test_proxies, timeout=10)
        if response.status_code == 200:
            print(f"   ✅ Proxy working: {response.json().get('ip')}")
            return True
        return False
    except Exception as e:
        print(f"   ❌ Proxy failed: {str(e)[:50]}")
        return False

def get_working_proxy():
    """Get a working proxy from file"""
    proxies = load_proxies()
    if not proxies:
        print("❌ No proxies found in file!")
        return None
    
    random.shuffle(proxies)
    
    for proxy_str in proxies[:30]:  # Test first 30
        proxy_config = parse_proxy(proxy_str)
        if proxy_config:
            print(f"🔄 Testing: {proxy_config['label']}")
            if test_proxy(proxy_config):
                print(f"✅ Found working proxy: {proxy_config['label']}")
                return proxy_config
    
    print("❌ No working proxy found! Using direct connection.")
    return None

# ============================================================
# CREATE PROXY EXTENSION
# ============================================================
def create_proxy_extension(proxy_config):
    """Create Chrome extension for proxy"""
    if not proxy_config:
        return None
    
    host = proxy_config.get("host")
    port = proxy_config.get("port")
    username = proxy_config.get("username")
    password = proxy_config.get("password")
    
    if not host or not port:
        return None
    
    ext_dir = BASE_DIR / f"proxy_ext_{host}_{port}"
    os.makedirs(ext_dir, exist_ok=True)
    
    manifest = {
        "version": "1.0.0",
        "manifest_version": 3,
        "name": f"Chrome Proxy {host}",
        "permissions": [
            "proxy",
            "tabs",
            "storage",
            "webRequest",
            "webRequestAuthProvider"
        ],
        "host_permissions": ["<all_urls>"],
        "background": {
            "service_worker": "background.js"
        }
    }
    
    background = f"""
    const config = {{
        mode: "fixed_servers",
        rules: {{
            singleProxy: {{
                scheme: "http",
                host: "{host}",
                port: parseInt({port})
            }}
        }}
    }};
    
    chrome.proxy.settings.set({{
        value: config,
        scope: "regular"
    }}, () => {{
        console.log("Proxy configured: {host}:{port}");
    }});
    """
    
    if username and password:
        background += f"""
    chrome.webRequest.onAuthRequired.addListener(
        (details, callback) => {{
            callback({{
                authCredentials: {{
                    username: "{username}",
                    password: "{password}"
                }}
            }});
        }},
        {{urls: ["<all_urls>"]}},
        ["blocking"]
    );
    """
    
    with open(ext_dir / "manifest.json", "w") as f:
        json.dump(manifest, f)
    with open(ext_dir / "background.js", "w") as f:
        f.write(background)
    
    print(f"✅ Proxy extension created: {host}:{port}")
    return str(ext_dir.absolute())

# ============================================================
# XHR INTERCEPT SCRIPT
# ============================================================
XHR_INTERCEPT_JS = """
(function () {
    if (window.__ajax_log_installed) return;
    window.__ajax_log_installed = true;
    window.__ajax_log = [];

    var _open = XMLHttpRequest.prototype.open;
    var _send = XMLHttpRequest.prototype.send;

    XMLHttpRequest.prototype.open = function (method, url) {
        this.__url = url || '';
        return _open.apply(this, arguments);
    };

    XMLHttpRequest.prototype.send = function (body) {
        var xhr = this;
        xhr.addEventListener('load', function () {
            try {
                if (xhr.__url && xhr.__url.indexOf('admin-ajax.php') !== -1) {
                    window.__ajax_log.push({
                        url: xhr.__url,
                        status: xhr.status,
                        body: xhr.responseText || ''
                    });
                }
            } catch (e) {}
        });
        return _send.apply(this, arguments);
    };

    if (window.fetch) {
        var _fetch = window.fetch;
        window.fetch = function (input, init) {
            var url = typeof input === 'string' ? input : (input.url || '');
            return _fetch.apply(this, arguments).then(function (resp) {
                if (url.indexOf('admin-ajax.php') !== -1) {
                    resp.clone().text().then(function (text) {
                        window.__ajax_log.push({
                            url: url,
                            status: resp.status,
                            body: text || ''
                        });
                    }).catch(function(){});
                }
                return resp;
            });
        };
    }
})();
"""

# ============================================================
# BUILD UPLOAD URL
# ============================================================
def build_upload_url(path_uuid: str, filename: str) -> str:
    uuid = re.sub(r'[^a-zA-Z0-9_-]', '', str(path_uuid))
    return (
        f"{SITE_BASE}/wp-content/uploads/"
        f"wp_dndcf7_uploads/wpcf7-files/{uuid}/{filename}"
    )

# ============================================================
# EXTRACT URL FROM PAYLOAD
# ============================================================
def extract_urls_from_payload(payload, pdf_name: str):
    urls = set()
    
    if not isinstance(payload, dict):
        return urls
    
    if payload.get("success") is not True:
        return urls
    
    inner = payload.get("data")
    if not isinstance(inner, dict):
        return urls
    
    path_uuid = inner.get("path")
    file_name = inner.get("file")
    if path_uuid and file_name:
        built = build_upload_url(path_uuid, file_name)
        if built:
            urls.add(built)
            print(f"   ✅ Constructed URL: {built}")
    
    direct = inner.get("url") or inner.get("file_url")
    if isinstance(direct, str) and direct.startswith("http"):
        urls.add(direct)
        print(f"   ✅ Direct URL: {direct}")
    
    raw = json.dumps(payload, ensure_ascii=False)
    patterns = [
        r'https?://[^\s"\'\\]+wp_dndcf7_uploads/[^\s"\'\\]+\.pdf',
        r'https?://[^\s"\'\\]+wpcf7-files/[^\s"\'\\]+\.pdf',
        rf'https?://[^\s"\'\\]+{re.escape(pdf_name)}',
    ]
    for pat in patterns:
        for m in re.findall(pat, raw, re.I):
            urls.add(m)
            print(f"   ✅ Regex URL: {m}")
    
    return urls

# ============================================================
# POLL AJAX LOG
# ============================================================
def poll_ajax_log(driver, pdf_name: str, timeout: int = 40):
    urls = set()
    seen = set()
    deadline = time.time() + timeout
    
    print(f"\n⏳ Polling XHR log (max {timeout}s)...")
    
    while time.time() < deadline:
        time.sleep(1.5)
        try:
            log = driver.execute_script("return window.__ajax_log || [];")
        except Exception as e:
            print(f"   ⚠️ Error getting log: {e}")
            continue
        
        for idx, entry in enumerate(log):
            if idx in seen:
                continue
            seen.add(idx)
            
            body = entry.get("body", "") if isinstance(entry, dict) else ""
            status = entry.get("status", "?") if isinstance(entry, dict) else "?"
            url = entry.get("url", "") if isinstance(entry, dict) else "?"
            
            print(f"\n   📡 admin-ajax [{status}] {url}")
            
            if not body or body == "0":
                print(f"      ⚠️ Empty response (body: {body})")
                continue
            
            if body:
                print(f"      Body preview: {str(body)[:200]}...")
            
            try:
                payload = json.loads(body)
            except Exception:
                payload = None
            
            if isinstance(payload, dict):
                extracted = extract_urls_from_payload(payload, pdf_name)
                urls |= extracted
            else:
                if payload == 0:
                    print("   ℹ️ Ignoring admin-ajax body: 0")
                elif payload is not None:
                    print(f"   ℹ️ Non-dict JSON payload: {type(payload).__name__}")
            
            if isinstance(body, str):
                patterns = [
                    r'https?://[^\s"\'\\]+wp_dndcf7_uploads/[^\s"\'\\]+\.pdf',
                    r'https?://[^\s"\'\\]+wpcf7-files/[^\s"\'\\]+\.pdf',
                    rf'https?://[^\s"\'\\]+{re.escape(pdf_name)}',
                ]
                for pat in patterns:
                    for m in re.findall(pat, body, re.I):
                        urls.add(m)
                        print(f"   ✅ Regex URL from text: {m}")
        
        if urls:
            print(f"   ✅ {len(urls)} URL(s) captured!")
            break
    
    return urls

# ============================================================
# CREATE SAMPLE PDF
# ============================================================
def create_sample_pdf():
    pdf_dir = BASE_DIR / "input_pdfs"
    pdf_dir.mkdir(exist_ok=True)
    
    if PDF_PATH.exists():
        print(f"✅ PDF exists: {PDF_PATH}")
        return PDF_PATH
    
    print(f"📝 Creating PDF: {PDF_PATH}")
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        c = canvas.Canvas(str(PDF_PATH), pagesize=letter)
        c.drawString(100, 750, "Roots Community Health - Contact Form")
        c.drawString(100, 730, f"File: {PDF_NAME}")
        c.drawString(100, 710, "Test submission document.")
        c.save()
        print(f"✅ Created PDF: {PDF_PATH}")
    except:
        with open(PDF_PATH, "w") as f:
            f.write(f"Roots Community Health - Contact Form\nFile: {PDF_NAME}\n")
        print(f"✅ Created PDF (text): {PDF_PATH}")
    
    return PDF_PATH

# ============================================================
# MAIN FUNCTION
# ============================================================
def main():
    print("\n" + "="*70)
    print("📄 ROOTS COMMUNITY HEALTH - CONTACT FORM")
    print("="*70)
    print(f"📁 Target: {TARGET_URL}")
    print(f"📄 PDF: {PDF_NAME}")
    print("="*70)
    print("ℹ️  XHR Intercept + Proxy Rotation")
    print("="*70)
    
    # Get working proxy
    proxy_config = get_working_proxy()
    
    if proxy_config:
        print(f"\n🌐 Using Proxy: {proxy_config['label']}")
    else:
        print("\n🌐 Using Direct Connection (No Proxy)")
    
    # Create PDF
    pdf_path = create_sample_pdf()
    if not pdf_path.exists():
        print(f"❌ PDF not found: {pdf_path}")
        return
    
    # Create proxy extension
    ext_path = None
    if proxy_config:
        print("\n🔧 Creating proxy extension...")
        ext_path = create_proxy_extension(proxy_config)
        if ext_path:
            print(f"✅ Extension created")
    
    # Launch Chrome
    print("\n🌐 Launching Chrome...")
    options = uc.ChromeOptions()
    if ext_path:
        options.add_argument(f"--load-extension={ext_path}")
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    
    driver = uc.Chrome(options=options)
    
    try:
        # ============================================================
        # INJECT XHR INTERCEPT
        # ============================================================
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": XHR_INTERCEPT_JS
        })
        print("✅ XHR Intercept injected")
        
        # ============================================================
        # NAVIGATE
        # ============================================================
        print(f"\n🌐 Opening: {TARGET_URL}")
        driver.get(TARGET_URL)
        
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(3)
        
        # ============================================================
        # FIND FILE INPUT
        # ============================================================
        file_input = None
        selectors = [
            "input[type='file']",
            ".wpcf7-file input",
            ".wpcf7-form input[type='file']",
            "input[name*='file']",
            "input[name*='upload']",
        ]
        
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for elem in elements:
                    if elem.is_enabled():
                        file_input = elem
                        break
                if file_input:
                    print(f"✅ Found file input: {selector}")
                    break
            except:
                continue
        
        if not file_input:
            inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
            if inputs:
                file_input = inputs[0]
                print("✅ Found file input via XPath")
            else:
                raise Exception("No file input found")
        
        # Make input visible
        driver.execute_script("""
            arguments[0].style.display = 'block';
            arguments[0].style.visibility = 'visible';
            arguments[0].style.opacity = '1';
            arguments[0].style.height = 'auto';
            arguments[0].style.width = 'auto';
            arguments[0].style.position = 'relative';
            arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});
        """, file_input)
        
        time.sleep(1)
        
        # ============================================================
        # UPLOAD PDF
        # ============================================================
        print(f"\n📤 Uploading: {PDF_PATH.name}")
        file_input.send_keys(str(PDF_PATH))
        print("✅ PDF uploaded!")
        
        # ============================================================
        # POLL FOR URL VIA XHR
        # ============================================================
        urls = poll_ajax_log(driver, PDF_NAME, timeout=40)
        
        # ============================================================
        # SAVE SCREENSHOT
        # ============================================================
        driver.save_screenshot(str(BASE_DIR / "roots_result.png"))
        print("📸 Screenshot saved")
        
        # ============================================================
        # RESULTS
        # ============================================================
        print("\n" + "="*70)
        if urls:
            pdf_url = sorted(urls)[0]
            pdf_url = pdf_url.replace('\\/', '/')
            print("✅ SUCCESS!")
            print(f"🔗 PDF URL: {pdf_url}")
            with open(BASE_DIR / "roots_url.txt", "w") as f:
                f.write(pdf_url)
            print(f"📁 URL saved to: roots_url.txt")
        else:
            print("⚠️ Upload completed but URL not captured")
            print("💡 Check screenshot for manual URL")
        print("="*70)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        driver.quit()
        print("✅ Browser closed")

if __name__ == "__main__":
    main()