"""Adds the sample data to the hosted site: python scripts/seed_hosted.py https://your-site.onrender.com

Reads the site's environment variables from .local/render.env. Works from this PC, with the hosted database and the
hosted chain, so that the QR codes carry the public address. Reuses the passwords in .local/demo-accounts.json.
"""
import json
import os
import sys
from pathlib import Path

import certifi
from dotenv import dotenv_values
from eth_account import Account
from eth_utils import keccak, to_checksum_address
from rlp import encode

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / ".local"
url = sys.argv[1].rstrip("/")
values = dotenv_values(LOCAL / "render.env")

# The registry is the owner's first transaction, so its address follows from the owner's key.
owner = Account.from_key(values["REGISTRY_OWNER_PRIVATE_KEY"]).address
address = to_checksum_address(keccak(encode([bytes.fromhex(owner[2:]), 0]))[12:])
abi = json.loads((ROOT / "contracts/artifacts/contracts/CertificateRegistry.sol/CertificateRegistry.json").read_text())["abi"]
deployment = LOCAL / "hosted-deployment.json"
deployment.write_text(json.dumps({"address": address, "abi": abi}))

os.environ.update(values)
os.environ.update(
    DJANGO_SETTINGS_MODULE="config.settings",
    DJANGO_DEBUG="true",  # sample data is refused otherwise
    PUBLIC_BASE_URL=url,
    BLOCKCHAIN_RPC_URL=f"{url}/api/blockchain/rpc/",
    DEPLOYMENT_FILE=str(deployment),
)
os.environ.setdefault("DB_PORT", "5432")  # otherwise the port in the local .env is used
os.environ.setdefault("PGSSLMODE", "verify-full")
os.environ.setdefault("PGSSLROOTCERT", certifi.where())
sys.path.insert(0, str(ROOT / "backend"))

import django  # noqa: E402

django.setup()
from django.core.management import call_command  # noqa: E402

call_command("seed_demo", accounts=LOCAL / "demo-accounts.json")
