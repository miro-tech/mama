#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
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

FILENAME = "mama_registration.json"

CHARS = string.ascii_letters + string.digits


def generate():
    return ''.join(secrets.choice(CHARS) for _ in range(16))


# ==========================================
# GENERATE PARAMETERS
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

success = False

try:
    response = requests.post(
        REGISTER_URL,
        headers=headers,
        json=payload,
        timeout=30
    )

    result["http_status"] = response.status_code

    try:
        result["response"] = response.json()
    except ValueError:
        result["response"] = response.text

    success = response.ok

    print("\nRegistration HTTP:", response.status_code)
    print("Response:")
    print(json.dumps(
        result["response"],
        ensure_ascii=False,
        indent=2
    ))

except requests.RequestException as e:
    result["registration_error"] = str(e)
    print("\nRegistration ERROR:", e)


# ==========================================
# SAVE TO GIST
# ==========================================

print("\nUpdating GitHub Gist...")

gist_headers = {
    "Authorization": f"Bearer {GIST_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28"
}

gist_payload = {
    "files": {
        FILENAME: {
            "content": json.dumps(
                result,
                ensure_ascii=False,
                indent=2
            )
        }
    }
}

try:
    gist_response = requests.patch(
        f"{GIST_API}/{GIST_ID}",
        headers=gist_headers,
        json=gist_payload,
        timeout=30
    )

    print("Gist HTTP:", gist_response.status_code)

    if gist_response.ok:
        gist_data = gist_response.json()
        print("Gist updated successfully!")
        print("Gist URL:", gist_data.get("html_url"))
        print("File:", FILENAME)
    else:
        print("Gist update failed:")
        print(gist_response.text)
        raise SystemExit(1)

except requests.RequestException as e:
    print("Gist ERROR:", e)
    raise SystemExit(1)


print("\n" + "=" * 55)
print("FINISHED")
print("Registration:", "SUCCESS" if success else "FAILED")
print("Gist: SAVED")
print("=" * 55)

if not success:
    raise SystemExit(1)
