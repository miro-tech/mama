
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import socket
import ssl
import hashlib
import subprocess
import requests

# ==========================================
# SETTINGS
# ==========================================

URL = "https://sub.mamalovesyou.xyz/5c7aa2d87ace06ae90472e48/YUCgLD3TVMfjzCya"
HOST = "sub.mamalovesyou.xyz"

USER_AGENTS = [
    "Mozilla/5.0 (Linux; Android 16; Mobile) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36",
    "curl/8.0",
    "Happ/4.8.0/Android"
]


def section(title):
    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


# ==========================================
# 1. DNS
# ==========================================

section("1. DNS RESOLUTION")

try:
    addresses = socket.getaddrinfo(HOST, 443)

    unique = sorted(set(
        item[4][0] for item in addresses
    ))

    for ip in unique:
        print("IP:", ip)

except Exception as e:
    print("DNS ERROR:", repr(e))


# ==========================================
# 2. TLS
# ==========================================

section("2. TLS CERTIFICATE")

try:
    context = ssl.create_default_context()

    with socket.create_connection(
        (HOST, 443), timeout=15
    ) as sock:

        with context.wrap_socket(
            sock, server_hostname=HOST
        ) as tls:

            cert = tls.getpeercert()

            print("TLS:", tls.version())
            print("Cipher:", tls.cipher()[0])
            print("Subject:", cert.get("subject"))
            print("Issuer:", cert.get("issuer"))
            print("Expires:", cert.get("notAfter"))

except Exception as e:
    print("TLS ERROR:", repr(e))


# ==========================================
# 3. REQUESTS USER-AGENT TESTS
# ==========================================

section("3. REQUESTS USER-AGENT TESTS")

for index, ua in enumerate(USER_AGENTS, 1):

    print(f"\n--- TEST {index} ---")
    print("User-Agent:", ua)

    try:
        response = requests.get(
            URL,
            headers={
                "User-Agent": ua,
                "Accept": "*/*",
                "Cache-Control": "no-cache"
            },
            timeout=40,
            allow_redirects=True
        )

        print("HTTP:", response.status_code)
        print("Final URL:", response.url.split("?")[0])
        print("Redirects:", len(response.history))
        print("Server:", response.headers.get("Server"))
        print("Via:", response.headers.get("Via"))
        print("Content-Type:", response.headers.get("Content-Type"))
        print("Content-Length:", response.headers.get("Content-Length"))
        print("Downloaded bytes:", len(response.content))

        print(
            "SHA256:",
            hashlib.sha256(response.content).hexdigest()
        )

        if response.status_code >= 400:
            print("Error body:")
            print(response.text[:700])
        else:
            print("BODY: Successfully received (hidden)")

    except requests.RequestException as e:
        print("REQUEST ERROR:", repr(e))


# ==========================================
# 4. CURL TEST
# ==========================================

section("4. CURL TEST")

try:
    result = subprocess.run(
        [
            "curl",
            "-sS",
            "-L",
            "--max-time", "40",
            "-o", "/dev/null",
            "-w",
            "HTTP: %{http_code}\n"
            "Remote IP: %{remote_ip}\n"
            "Content type: %{content_type}\n"
            "Downloaded: %{size_download} bytes\n"
            "Time: %{time_total} sec\n",
            "-H", "Accept: */*",
            "-H", "User-Agent: Mozilla/5.0",
            URL
        ],
        capture_output=True,
        text=True,
        timeout=45
    )

    print(result.stdout)

    if result.stderr:
        print("CURL STDERR:", result.stderr[:1000])

    print("CURL EXIT CODE:", result.returncode)

except Exception as e:
    print("CURL ERROR:", repr(e))


# ==========================================
# 5. IPV4 / IPV6 TEST
# ==========================================

section("5. NETWORK FAMILY TEST")

for family in ["-4", "-6"]:

    print("\nTesting:", family)

    try:
        result = subprocess.run(
            [
                "curl",
                family,
                "-sS",
                "-L",
                "--max-time", "25",
                "-o", "/dev/null",
                "-w",
                "HTTP: %{http_code} | "
                "IP: %{remote_ip} | "
                "Time: %{time_total}s\n",
                URL
            ],
            capture_output=True,
            text=True,
            timeout=30
        )

        print(result.stdout.strip())

        if result.stderr:
            print("ERROR:", result.stderr[:500])

        print("EXIT:", result.returncode)

    except Exception as e:
        print("ERROR:", repr(e))


# ==========================================
# FINISH
# ==========================================

section("DIAGNOSTICS FINISHED")

print("All tests completed.")
print("Subscription content was not printed.")
