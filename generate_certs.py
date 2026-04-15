"""
generate_certs.py — Generate a self-signed SSL certificate for local testing.

Run this once before starting the server:
    python generate_certs.py
"""

import subprocess
import os
import sys


def generate():
    cert = 'cert.pem'
    key  = 'key.pem'

    if os.path.exists(cert) and os.path.exists(key):
        print("[INFO] cert.pem and key.pem already exist. Delete them to regenerate.")
        return

    cmd = [
        'openssl', 'req', '-x509',
        '-newkey', 'rsa:2048',
        '-keyout', key,
        '-out',    cert,
        '-days',   '365',
        '-nodes',
        '-subj',   '/CN=localhost'
    ]

    print("[INFO] Generating self-signed SSL certificate...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print("[ERROR] openssl failed:")
        print(result.stderr)
        sys.exit(1)

    print(f"[OK] Generated {cert} and {key}")
    print("[OK] You can now start the server with: python server.py")


if __name__ == '__main__':
    generate()