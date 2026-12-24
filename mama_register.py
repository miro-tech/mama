
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import json
import time
import base64
import secrets
import string
import requests

from datetime import datetime, timezone

REGISTER_URL = "https://sub.mamalovesyou.xyz/app/register"
GIST_API = "https://api.github.com/gists"

GIST_ID = os.environ["GIST_ID"]
GIST_TOKEN = os.environ["GIST_TOKEN"]

REG_FILE = "mama_registration.json"
CONFIG_FILE = "mama_configs.txt"

CHARS = string.ascii_letters + string.digits

SCHEMES = (
    "vless", "vmess", "trojan", "ss", "shadowsocks",
    "hysteria", "hysteria2", "tuic", "wireguard",
    "socks", "http", "https"
)

session = requests.Session()


def generate():
    return ''.join(secrets.choice(CHARS) for _ in range(16))


def extract_configs(content):
    if isinstance(content, bytes):
        text = content.decode("utf-8", errors="replace")
    else:
        text = str(content)

    pattern = (
        r'(?i)\b(?:'
        + "|".join(re.escape(s) for s in SCHEMES)
        + r')://[^\s<>"\']+'
    )

    def find_links(data):
        found = re.findall(pattern, data)
        result = []

        for link in found:
            link = link.rstrip(".,;)]}")
            if link not in result:
                result.append(link)

        return result

    links = find_links(text)

    # Попытка декодирования Base64
    if not links:
        compact = re.sub(r"\s+", "", text)

        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                padded = compact + "=" * (-len(compact) % 4)
                decoded = decoder(padded)
                decoded_text = decoded.decode(
                    "utf-8", errors="replace"
                )

                links = find_links(decoded_text)

                if links:
                    break
            except Exception:
                continue

    return links


# ==========================================
# GENERATE
# ==========================================

device_id = generate()
cap1 = generate()
cap2 = generate()

capabilities = [cap1, cap2]
caps_string = ",".join(capabilities)

print("=" * 55)
print("MAMA VPN REGISTRATION")
print("=" * 55)

print("Device ID:", device_id)
print("CAP1:", cap1)
print("CAP2:", cap2)


# ==========================================
# REGISTER
# ==========================================

payload = {
    "deviceId": device_id,
    "capabilities": capabilities
}

headers = {
    "Content-Type": "application/json",
    "X-Mama-Caps": caps_string,
    "X-Mama-Lang": "ru"
}

result = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "deviceId": device_id,
    "capabilities": capabilities,
    "X-Mama-Caps": caps_string,
    "request": payload
}

registration_ok = False
subscription_url = None

try:
    response = session.post(
        REGISTER_URL,
        headers=headers,
        json=payload,
        timeout=30
    )

    result["http_status"] = response.status_code

    try:
        api_data = response.json()
    except ValueError:
        api_data = response.text

    result["response"] = api_data

    print("\nRegistration HTTP:", response.status_code)

    if response.ok and isinstance(api_data, dict):
        registration_ok = True

        subscription = api_data.get("subscription", {})

        if isinstance(subscription, dict):
            subscription_url = subscription.get("url")

except requests.RequestException as e:
    result["registration_error"] = str(e)
    print("Registration ERROR:", e)


# ==========================================
# DOWNLOAD SUBSCRIPTION WITH RETRIES
# ==========================================

configs = []
subscription_ok = False

if subscription_url:
    result["subscription_url"] = subscription_url

    delays = [5, 10, 20, 30, 60]

    for attempt in range(1, 6):
        print(
            f"\nSubscription download "
            f"[{attempt}/5]"
        )

        try:
            sub_response = session.get(
                subscription_url,
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Accept": "*/*"
                },
                timeout=60
            )

            print("HTTP:", sub_response.status_code)

            if sub_response.status_code in (
                429, 500, 502, 503, 504
            ):
                if attempt < 5:
                    print(
                        f"Temporary server error. "
                        f"Waiting {delays[attempt-1]} seconds..."
                    )
                    time.sleep(delays[attempt-1])
                    continue

            sub_response.raise_for_status()

            configs = extract_configs(sub_response.content)

            if configs:
                subscription_ok = True
                result["subscription_http_status"] = (
                    sub_response.status_code
                )
                result["configs_count"] = len(configs)
                print("Configs found:", len(configs))
                break

            print("No configuration links found.")

            result["configs_count"] = 0
            result["subscription_error"] = (
                "Subscription downloaded but no links found"
            )
            break

        except requests.RequestException as e:
            print("Download error:", e)

            result["subscription_error"] = str(e)

            if attempt < 5:
                print(
                    f"Waiting {delays[attempt-1]} seconds..."
                )
                time.sleep(delays[attempt-1])

else:
    result["subscription_error"] = "Subscription URL not found"


# ==========================================
# PREPARE GIST
# ==========================================

gist_files = {
    REG_FILE: {
        "content": json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        )
    }
}

# ВАЖНО:
# Если конфиги получены, обновляем файл.
# Если нет — не трогаем старый файл в Gist.

if configs:
    gist_files[CONFIG_FILE] = {
        "content": "\n".join(configs) + "\n"
    }

    print("\nUpdating config file:", CONFIG_FILE)

else:
    print(
        "\nNo new configs. "
        "Previous Gist config file will be preserved."
    )


# ==========================================
# UPDATE GIST
# ==========================================

print("\nUpdating GitHub Gist...")

gist_headers = {
    "Authorization": f"Bearer {GIST_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28"
}

try:
    gist_response = session.patch(
        f"{GIST_API}/{GIST_ID}",
        headers=gist_headers,
        json={
            "files": gist_files
        },
        timeout=30
    )

    print("Gist HTTP:", gist_response.status_code)

    if not gist_response.ok:
        print(gist_response.text)
        raise SystemExit(1)

    gist_data = gist_response.json()

    print("Gist updated successfully!")
    print("Gist URL:", gist_data.get("html_url"))

    print("\nFiles saved:")

    for filename in gist_files:
        print("-", filename)

except requests.RequestException as e:
    print("Gist ERROR:", e)
    raise SystemExit(1)


# ==========================================
# SUMMARY
# ==========================================

print("\n" + "=" * 55)
print("FINISHED")
print("Registration:", registration_ok)
print("Subscription:", subscription_ok)
print("Configs found:", len(configs))
print("Gist: SAVED")
print("=" * 55)

if not registration_ok or not subscription_ok or not configs:
    raise SystemExit(1)
