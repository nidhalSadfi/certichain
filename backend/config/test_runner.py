"""Runs the tests against a real, throwaway Ganache chain with the real contract deployed on it."""
import logging
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from django.conf import settings
from django.test.runner import DiscoverRunner

CONTRACTS = settings.PROJECT_ROOT / "contracts"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class BlockchainTestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        logging.getLogger("certichain").setLevel(logging.CRITICAL)
        self.folder = Path(tempfile.mkdtemp(prefix="certichain-tests-"))
        port = free_port()
        settings.BLOCKCHAIN_RPC_URL = f"http://127.0.0.1:{port}"
        settings.CONTRACT_DEPLOYMENT_FILE = self.folder / "deployment.json"
        settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast, tests only
        env = {
            **os.environ,
            "BLOCKCHAIN_RPC_URL": settings.BLOCKCHAIN_RPC_URL,
            "DEPLOYMENT_FILE": str(settings.CONTRACT_DEPLOYMENT_FILE),
            "GANACHE_IN_MEMORY": "1",
        }
        self.chain = subprocess.Popen(["node", "scripts/ganache.js"], cwd=CONTRACTS, env=env, stdout=subprocess.DEVNULL)
        self._wait(port)
        subprocess.run(
            ["node", "node_modules/hardhat/internal/cli/bootstrap.js", "run", "scripts/deploy.js", "--network", "ganache"],
            cwd=CONTRACTS,
            env=env,
            check=True,
        )

    def _wait(self, port):
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                return
            except OSError:
                if self.chain.poll() is not None:
                    break
                time.sleep(0.25)
        raise RuntimeError("Ganache did not start. Run npm install in contracts/.")

    def teardown_test_environment(self, **kwargs):
        self.chain.terminate()
        self.chain.wait(timeout=15)
        shutil.rmtree(self.folder, ignore_errors=True)
        super().teardown_test_environment(**kwargs)
