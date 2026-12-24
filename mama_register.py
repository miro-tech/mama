#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import json
import base64
import secrets
import string
from datetime import datetime, timezone

import requests

# ==========================================
# SETTINGS
# ==========================================

REGISTER_URL = "https://sub.mamalovesyou.xyz/app/register"
GIST_API = "https://api.github.com/gists"

GIST_ID = os.environ["GIST_ID"]
GIST_TOKEN = os.environ["GIST_TOKEN"]

REG_FILE = "mama_registration.json"
CONFIG_FILE = "mama_configs.txt"

CHARS = string.ascii_letters + string.digits

SCHEMES = (
    "vless",
    "vmess",
    "trojan",
    "ss",
    "shadowsocks",
    "hysteria",
    "hysteria2",
    "tuic",
    "wireguard",
    "socks",
    "http",
    "https"
)


def generate():
    return ''.join(secrets.choice(CHARS) for _ in range(16))


def extract_configs(content):
    """Извлекает VPN URI из обычного или Base64 содержимого."""

    if isinstance(content, bytes):
        text = content.decode("utf-8", errors="replace")
    else:
        text = str(content)

    def find_links(data):
        pattern = (
            r'(?i)\b(?:'
            + "|".join(re.escape(s) for s in SCHEMES)
            + r')://[^\s<>"\']+'
        )

        links = re.findall(pattern, data)

        cleaned = []

        for link in links:
            link = link.rstrip(".,;)]}")
            if link not in cleaned:
                cleaned.append(link)

        return cleaned

    links = find_links(text)

    # Если это Base64 подписка, декодируем и ищем повторно.
    if not links:
        try:
            compact = re.sub(r"\s+", "", text)
            compact += "=" * (-len(compact) % 4)

            decoded = base64.b64decode(
                compact,
                validate=True
            )

            decoded_text = decoded.decode(
                "utf-8",
                errors="replace"
            )

            links = find_links(decoded_text)

        except Exception:
            pass

    return links


# ==========================================
# GENERATE DEVICE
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

headers = {
    "Content-Type": "application/json",
    "X-Mama-Caps": caps_string,
    "X-Mama-Lang": "ru"
}

payload = {
    "deviceId": device_id,
    "capabilities": capabilities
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
    response = requests.post(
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

        subscription_url = (
            api_data.get("subscription", {}).get("url")
        )

    print(json.dumps(
        api_data,
        ensure_ascii=False,
        indent=2
    ))

except requests.RequestException as e:
    result["registration_error"] = str(e)
    print("\nRegistration ERROR:", e)


# ==========================================
# DOWNLOAD SUBSCRIPTION
# ==========================================

configs = []
subscription_ok = False

if subscription_url:
    print("\nDownloading subscription...")
    print("URL:", subscription_url)

    try:
        sub_response = requests.get(
            subscription_url,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "*/*"
            },
            timeout=60
        )

        print("Subscription HTTP:", sub_response.status_code)

        sub_response.raise_for_status()

        configs = extract_configs(sub_response.content)
        subscription_ok = True

        result["subscription_url"] = subscription_url
        result["subscription_http_status"] = sub_response.status_code
        result["configs_count"] = len(configs)

        print("\nFound configurations:", len(configs))

        for i, config in enumerate(configs, 1):
            print(f"{i}. {config[:100]}")

    except requests.RequestException as e:
        result["subscription_error"] = str(e)
        print("Subscription ERROR:", e)

else:
    result["subscription_error"] = (
        "Registration response does not contain subscription.url"
    )
    print("\nSubscription URL not found!")


# ==========================================
# PREPARE GIST FILES
# ==========================================

config_text = "\n".join(configs)

if config_text:
    config_text += "\n"

gist_files = {
    REG_FILE: {
        "content": json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        )
    },
    CONFIG_FILE: {
        "content": config_text
    }
}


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
    gist_response = requests.patch(
        f"{GIST_API}/{GIST_ID}",
        headers=gist_headers,
        json={"files": gist_files},
        timeout=30
    )

    print("Gist HTTP:", gist_response.status_code)

    if not gist_response.ok:
        print(gist_response.text)
        raise SystemExit(1)

    gist_data = gist_response.json()

    print("Gist updated successfully!")
    print("Gist URL:", gist_data.get("html_url"))

    print("\nSaved files:")
    print("-", REG_FILE)
    print("-", CONFIG_FILE)

except requests.RequestException as e:
    print("Gist ERROR:", e)
    raise SystemExit(1)


# ==========================================
# SUMMARY
# ==========================================

print("\n" + "=" * 55)
print("FINISHED")
print("Registration:", "SUCCESS" if registration_ok else "FAILED")
print("Subscription:", "SUCCESS" if subscription_ok else "FAILED")
print("Configs found:", len(configs))
print("Gist: SAVED")
print("=" * 55)

if not registration_ok or not subscription_ok or not configs:
    raise SystemExit(1)
