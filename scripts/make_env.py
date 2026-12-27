"""Create .env with random development secrets. Does nothing if .env exists."""
import secrets
import sys
from pathlib import Path

from eth_account import Account

ROOT = Path(__file__).resolve().parent.parent
target = ROOT / ".env"

if target.exists():
    print(".env already exists, leaving it unchanged.")
    sys.exit(0)

Account.enable_unaudited_hdwallet_features()
owner, mnemonic = Account.create_with_mnemonic()

values = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
    "DB_PASSWORD": secrets.token_urlsafe(24),
    "GANACHE_MNEMONIC": f'"{mnemonic}"',
    "REGISTRY_OWNER_PRIVATE_KEY": "0x" + owner.key.hex().removeprefix("0x"),
    "KEYSTORE_PASSPHRASE": secrets.token_urlsafe(32),
    "DEFAULT_FROM_EMAIL": '"CertiChain <no-reply@certichain.test>"',
}

lines = []
for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
    key = line.split("=", 1)[0]
    lines.append(f"{key}={values[key]}" if key in values else line)
target.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Created .env with random development secrets.")
