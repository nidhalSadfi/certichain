"""Runs a complete, throwaway CertiChain for the browser tests: own database, own in-memory chain, own port.

Started by Playwright. The development database and chain are never touched.
"""
import logging
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "e2e" / ".output"
PORT, CHAIN_PORT = 8001, 8546

os.environ.update(
    DB_NAME="certichain_e2e",
    BLOCKCHAIN_RPC_URL=f"http://127.0.0.1:{CHAIN_PORT}",
    GANACHE_IN_MEMORY="1",
    DEPLOYMENT_FILE=str(OUTPUT / "deployment.json"),
    EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend",
    EMAIL_FILE_PATH=str(OUTPUT / "mail"),
    PUBLIC_BASE_URL=f"http://localhost:{PORT}",
    THROTTLE_LOGIN="1000/min",
    THROTTLE_REGISTER="1000/min",
    THROTTLE_VERIFY="1000/min",
    THROTTLE_RPC="10000/min",
    DJANGO_SETTINGS_MODULE="config.settings",
)
shutil.rmtree(OUTPUT, ignore_errors=True)
OUTPUT.mkdir()
sys.path.insert(0, str(ROOT / "backend"))

import django  # noqa: E402
import psycopg  # noqa: E402
from django.conf import settings  # noqa: E402

database = settings.DATABASES["default"]
with psycopg.connect(
    dbname="postgres", user=database["USER"], password=database["PASSWORD"], host=database["HOST"], port=database["PORT"],
    autocommit=True,
) as connection:
    connection.execute("DROP DATABASE IF EXISTS certichain_e2e WITH (FORCE)")
    connection.execute("CREATE DATABASE certichain_e2e")

chain = subprocess.Popen(["node", "scripts/ganache.js"], cwd=ROOT / "contracts")
try:
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", CHAIN_PORT), timeout=1).close()
            break
        except OSError:
            time.sleep(0.25)
    subprocess.run(
        ["node", "node_modules/hardhat/internal/cli/bootstrap.js", "run", "scripts/deploy.js", "--network", "ganache"],
        cwd=ROOT / "contracts",
        check=True,
    )
    django.setup()
    from django.core.management import call_command

    from accounts.models import User

    call_command("migrate", interactive=False, verbosity=0)
    User.objects.create_superuser("operator", "operator@certichain.test", os.environ["E2E_PASSWORD"])
    logging.getLogger("django.server").setLevel(logging.ERROR)
    logging.getLogger("django.request").setLevel(logging.ERROR)
    call_command("runserver", f"127.0.0.1:{PORT}", use_reloader=False)
finally:
    chain.terminate()
