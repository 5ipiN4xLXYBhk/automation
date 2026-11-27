import os, re, json, sys, smtplib, requests
from email.message import EmailMessage

URL = "https://www.asics.com/at/de-at/japan-pro/p/1203B203-020.html?size=10.5"
SIZE_EU, SIZE_US = "44.5", "10.5"
STATE = "state.json"
USER, PASS = os.environ["SMTP_USER"], os.environ["SMTP_PASS"]
TO = os.environ.get("MAIL_TO", USER)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "de-AT,de;q=0.9,en;q=0.8",
}

# Words/classes shops use to mark a size as not buyable
UNAVAILABLE = re.compile(
    r"unselectable|disabled|out-?of-?stock|not-?available|unavailable|sold-?out|"
    r"ausverkauft|nicht verfügbar|benachrichtig|notify", re.I)

r = requests.get(URL, headers=HEADERS, timeout=20)
if r.status_code in (403, 429):
    sys.exit(f"Blocked by ASICS (HTTP {r.status_code}) – try again later")
r.raise_for_status()
html = r.text

# 1) Size buttons: tags whose attributes carry the size value, or that wrap the "44.5" label
tags = re.findall(rf'<[a-z]+\b[^>]*"(?:{re.escape(SIZE_US)}|{re.escape(SIZE_EU)})"[^>]*>', html, re.I)
tags += re.findall(rf'(<(?:button|a|li|label|div|span)\b[^>]*>)\s*{SIZE_EU.replace(".", "[.,]")}\s*<', html, re.I)
for t in tags[:5]:
    print("size tag:", t[:200])

available = None
if tags:
    available = any(not UNAVAILABLE.search(t) for t in tags)
else:
    # 2) Fallback: structured data for the preselected size (?size=10.5)
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        m = re.search(r'"availability"\s*:\s*"[^"]*?(InStock|OutOfStock|SoldOut|PreOrder|BackOrder)"', block)
        if m:
            print("ld+json availability:", m.group(1))
            available = m.group(1) in ("InStock", "PreOrder", "BackOrder")
            break

if available is None:
    sys.exit("Could not find size 44.5 on the page – page layout may have changed")

print(f"Size {SIZE_EU} available:", available)

try:
    was = json.load(open(STATE)).get("available", False)
except Exception:
    was = False

if available and not was:
    msg = EmailMessage()
    msg["Subject"] = f"ASICS JAPAN PRO: size {SIZE_EU} is available!"
    msg["From"], msg["To"] = USER, TO
    msg.set_content(f"Size {SIZE_EU} (US {SIZE_US}) is back in stock:\n{URL}")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(USER, PASS)
        s.send_message(msg)
    print("Email sent")

json.dump({"available": available}, open(STATE, "w"))