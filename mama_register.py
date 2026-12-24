
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import sys
import json
import time
import base64
import secrets
import string
import requests
from datetime import datetime, timezone

# ============================================================
# SETTINGS
# ============================================================

REGISTER_URL = "https://sub.mamalovesyou.xyz/app/register"

GIST_ID = os.getenv("GIST_ID", "").strip()
GIST_TOKEN = os.getenv("GIST_TOKEN", "").strip()

REGISTRATION_FILE = "mama_registration.json"
CONFIGS_FILE = "mama_configs.txt"

USER_AGENTS = [
    "Happ/4.8.0/Android",
    "curl/8.0",
    "Mozilla/5.0 (Linux; Android 16; Mobile) "
    "AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36",
]

RETRY_DELAYS = [5, 10, 20]

URI_PATTERN = re.compile(
    r'(?:'
    r'vless|vmess|trojan|ss|shadowsocks|'
    r'hysteria2|hysteria|tuic|wireguard|socks|http|https'
    r')://[^\s<>"\'`]+',
    re.IGNORECASE
)

ALPHABET = string.ascii_letters + string.digits


def random_id(length=16):
    return ''.join(secrets.choice(ALPHABET) for _ in range(length))


def log(message):
    print(message, flush=True)


# ============================================================
# REGISTER
# ============================================================

def register():

    device_id = random_id()
    cap1 = random_id()
    cap2 = random_id()

    headers = {
        "Content-Type": "application/json",
        "X-Mama-Caps": f"{cap1},{cap2}",
        "X-Mama-Lang": "ru",
        "User-Agent": "Happ/4.8.0/Android",
    }

    payload = {
        "deviceId": device_id,
        "capabilities": [cap1, cap2],
    }

    log("=" * 60)
    log("MAMA VPN REGISTRATION")
    log("=" * 60)
    log("Создаём новый Device ID и capabilities...")

    try:
        response = requests.post(
            REGISTER_URL,
            headers=headers,
            json=payload,
            timeout=30,
        )

        log(f"Registration HTTP: {response.status_code}")

        if response.status_code not in (200, 201):
            log("Ошибка регистрации:")
            log(response.text[:1500])
            return None

        data = response.json()

        log("Регистрация успешна.")
        log(f"Username: {data.get('username', 'unknown')}")
        log(f"Tier: {data.get('tier', 'unknown')}")
        log(f"Status: {data.get('status', 'unknown')}")

        return data

    except Exception as e:
        log(f"Registration exception: {e}")
        return None


# ============================================================
# SUBSCRIPTION DOWNLOAD
# ============================================================

def download_subscription(url):

    session = requests.Session()

    for attempt in range(1, len(RETRY_DELAYS) + 2):

        log("")
        log(f"DOWNLOAD ROUND {attempt}")
        log("-" * 50)

        for ua_index, user_agent in enumerate(USER_AGENTS, 1):

            headers = {
                "User-Agent": user_agent,
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "close",
            }

            log(f"[UA {ua_index}/{len(USER_AGENTS)}] {user_agent}")

            try:
                response = session.get(
                    url,
                    headers=headers,
                    timeout=(15, 45),
                    allow_redirects=True,
                )

                log(f"HTTP: {response.status_code}")
                log(f"Bytes: {len(response.content)}")

                if response.status_code == 200 and response.content:

                    log("Подписка успешно скачана.")
                    log(f"Final URL host: {response.url.split('/')[2]}")

                    return response.text

                log("Неудачный ответ. Пробуем следующий User-Agent.")

            except requests.RequestException as e:
                log(f"Request error: {e}")
                log("Пробуем следующий User-Agent.")

        if attempt <= len(RETRY_DELAYS):
            delay = RETRY_DELAYS[attempt - 1]
            log("")
            log(f"Все User-Agent не сработали. Пауза {delay} сек.")
            time.sleep(delay)

    session.close()

    log("Не удалось скачать подписку после всех попыток.")
    return None


# ============================================================
# CONFIG EXTRACTION
# ============================================================

def extract_uris(text):

    if not text:
        return []

    candidates = [text]
    seen_texts = {text}

    # Пробуем декодировать Base64, если содержимое закодировано.
    current = text.strip()

    for _ in range(3):

        compact = re.sub(r'\s+', '', current)

        if not compact or len(compact) < 16:
            break

        try:
            padded = compact + "=" * (-len(compact) % 4)

            decoded = base64.urlsafe_b64decode(
                padded.encode("ascii")
            ).decode("utf-8", errors="ignore")

            if not decoded or decoded in seen_texts:
                break

            seen_texts.add(decoded)
            candidates.append(decoded)
            current = decoded

        except Exception:
            break

    results = []
    seen = set()

    for candidate in candidates:

        for match in URI_PATTERN.findall(candidate):

            uri = match.rstrip(".,;)]}")

            if uri and uri not in seen:
                seen.add(uri)
                results.append(uri)

    return results


# ============================================================
# GIST UPDATE
# ============================================================

def update_gist(registration_data, configs=None):

    if not GIST_ID or not GIST_TOKEN:
        log("ОШИБКА: GIST_ID или GIST_TOKEN не заданы.")
        return False

    gist_url = f"https://api.github.com/gists/{GIST_ID}"

    headers = {
        "Authorization": f"Bearer {GIST_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "MamaVPN-Updater",
    }

    registration_data["_updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    files = {
        REGISTRATION_FILE: {
            "content": json.dumps(
                registration_data,
                ensure_ascii=False,
                indent=2,
            )
        }
    }

    if configs:
        files[CONFIGS_FILE] = {
            "content": "\n".join(configs) + "\n"
        }
        log(f"В Gist записываем конфигурации: {len(configs)}")
    else:
        log("Новых конфигураций нет.")
        log("Существующий mama_configs.txt оставляем без изменений.")

    payload = {
        "files": files
    }

    try:
        response = requests.patch(
            gist_url,
            headers=headers,
            json=payload,
            timeout=30,
        )

        log(f"Gist HTTP: {response.status_code}")

        if response.status_code == 200:
            log("Gist успешно обновлён.")
            return True

        log("Ошибка обновления Gist:")
        log(response.text[:2000])
        return False

    except requests.RequestException as e:
        log(f"Gist exception: {e}")
        return False


# ============================================================
# MAIN
# ============================================================

def main():

    log("=" * 60)
    log("MAMA VPN COLLECTOR")
    log(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    log("=" * 60)

    if not GIST_ID or not GIST_TOKEN:
        log("Не заданы GIST_ID / GIST_TOKEN.")
        sys.exit(1)

    # 1. Registration
    registration = register()

    if not registration:
        log("Регистрация не удалась.")
        sys.exit(1)

    # 2. Subscription URL
    subscription = registration.get("subscription") or {}
    subscription_url = subscription.get("url")

    if not subscription_url:
        log("В ответе регистрации отсутствует subscription.url.")
        update_gist(registration)
        sys.exit(1)

    # 3. Download
    subscription_text = download_subscription(subscription_url)

    if subscription_text is None:
        log("Подписка недоступна.")
        update_gist(registration)
        sys.exit(1)

    # 4. Extract configs
    configs = extract_uris(subscription_text)

    log("")
    log("=" * 60)
    log(f"Найдено конфигураций: {len(configs)}")
    log("=" * 60)

    for index, uri in enumerate(configs, 1):
        scheme = uri.split("://", 1)[0]
        log(f"{index}. {scheme}")

    # 5. Update Gist
    gist_ok = update_gist(
        registration,
        configs if configs else None,
    )

    if not configs:
        log("Конфигурации не найдены. Старый файл сохранён.")
        sys.exit(1)

    if not gist_ok:
        log("Не удалось сохранить результат в Gist.")
        sys.exit(1)

    log("")
    log("=" * 60)
    log("ГОТОВО")
    log(f"Username: {registration.get('username', 'unknown')}")
    log(f"Конфигураций: {len(configs)}")
    log("Gist обновлён.")
    log("=" * 60)


if __name__ == "__main__":
    main()
