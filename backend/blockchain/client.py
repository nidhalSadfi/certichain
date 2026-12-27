"""The only module that talks to the Ethereum node. Everything else goes through RegistryClient."""
import json
import logging
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import IntEnum
from functools import lru_cache
from uuid import UUID

import requests
from django.conf import settings
from eth_account import Account
from web3 import Web3
from web3.exceptions import (
    ContractLogicError,
    TimeExhausted,
    TransactionNotFound,
    Web3Exception,
    Web3RPCError,
)
from web3.logs import DISCARD

from .exceptions import BlockchainUnavailable, TransactionPending, TransactionRejected

logger = logging.getLogger("certichain.blockchain")

ERROR_MESSAGES = {
    "NotAuthorizedUniversity": "This wallet is not authorized to issue or revoke certificates.",
    "NotCertificateIssuer": "Only the university that issued this certificate can revoke it.",
    "UniversityAlreadyAuthorized": "This university wallet is already authorized.",
    "CertificateAlreadyRegistered": "This certificate ID is already registered on the blockchain.",
    "DocumentAlreadyRegistered": "This document is already registered on the blockchain.",
    "CertificateNotFound": "This certificate is not registered on the blockchain.",
    "CertificateAlreadyRevoked": "This certificate is already revoked.",
    "OwnableUnauthorizedAccount": "Only the registry owner can do this.",
}


class ChainStatus(IntEnum):
    """Mirrors the Status enum of the contract."""

    NOT_FOUND = 0
    VALID = 1
    HASH_MISMATCH = 2
    REVOKED = 3


@dataclass(frozen=True)
class ChainCertificate:
    document_hash: str
    issuer: str
    issued_at: datetime
    revoked: bool
    revoked_at: datetime | None


@dataclass(frozen=True)
class ChainEvent:
    transaction_hash: str
    block_number: int
    certificate_id: UUID
    issuer: str
    timestamp: datetime
    document_hash: str | None = None


def _time(seconds):
    return datetime.fromtimestamp(seconds, UTC)


def _hex(value):
    return "0x" + bytes(value).hex()


class RegistryClient:
    def __init__(self):
        self.w3 = Web3(Web3.HTTPProvider(settings.BLOCKCHAIN_RPC_URL, request_kwargs={"timeout": 10}))
        try:
            deployment = json.loads(settings.CONTRACT_DEPLOYMENT_FILE.read_text())
        except FileNotFoundError as error:
            raise BlockchainUnavailable("The contract is not deployed. Run scripts/setup.ps1.") from error
        self.address = Web3.to_checksum_address(deployment["address"])
        self.contract = self.w3.eth.contract(address=self.address, abi=deployment["abi"])
        self._errors = {
            Web3.keccak(text=f"{item['name']}({','.join(i['type'] for i in item['inputs'])})")[:4].hex(): item["name"]
            for item in deployment["abi"]
            if item["type"] == "error"
        }

    # --- Error translation ---

    @contextmanager
    def _guard(self):
        try:
            yield
        except (requests.RequestException, ConnectionError) as error:
            raise BlockchainUnavailable(str(error)) from error
        except ContractLogicError as error:
            raise TransactionRejected(self._reason(error)) from error
        except Web3RPCError as error:
            raise TransactionRejected(self._reason(error)) from error
        except Web3Exception as error:
            # For example an empty answer because no contract exists at the configured address.
            raise BlockchainUnavailable(str(error)) from error

    def _reason(self, error):
        text = f"{getattr(error, 'data', '')} {getattr(error, 'rpc_response', '')} {error}".lower()
        for selector, name in self._errors.items():
            if f"0x{selector.removeprefix('0x')}" in text:
                return ERROR_MESSAGES.get(name, f"The contract refused the transaction ({name}).")
        if "insufficient funds" in text:
            return "The wallet has no funds to pay the transaction fee."
        logger.error("Unrecognised blockchain error: %s", error)
        return "The blockchain refused the transaction."

    # --- Reading ---

    def status(self):
        with self._guard():
            return {
                "chain_id": self.w3.eth.chain_id,
                "block_number": self.w3.eth.block_number,
                "contract_address": self.address,
                "total_certificates": self.contract.functions.totalCertificates().call(),
                "total_revoked": self.contract.functions.totalRevoked().call(),
            }

    def is_authorized(self, address):
        with self._guard():
            return self.contract.functions.isAuthorizedUniversity(address).call()

    def balance(self, address):
        with self._guard():
            return self.w3.eth.get_balance(address)

    def knows_transaction(self, transaction_hash):
        with self._guard():
            try:
                self.w3.eth.get_transaction(transaction_hash)
                return True
            except TransactionNotFound:
                return False

    def get_certificate(self, certificate_id: UUID) -> ChainCertificate | None:
        with self._guard():
            if not self.contract.functions.isRegistered(certificate_id.bytes).call():
                return None
            digest, issuer, issued_at, revoked, revoked_at = self.contract.functions.getCertificate(
                certificate_id.bytes
            ).call()
        return ChainCertificate(
            document_hash=bytes(digest).hex(),
            issuer=issuer,
            issued_at=_time(issued_at),
            revoked=revoked,
            revoked_at=_time(revoked_at) if revoked else None,
        )

    def verify(self, certificate_id: UUID, document_hash: str) -> ChainStatus:
        with self._guard():
            return ChainStatus(
                self.contract.functions.verifyCertificate(certificate_id.bytes, bytes.fromhex(document_hash)).call()
            )

    def find_event(self, name, certificate_id: UUID) -> ChainEvent | None:
        """Look an issuance or revocation up in the chain's log, when its transaction hash is unknown."""
        with self._guard():
            logs = self.contract.events[name]().get_logs(
                from_block=0, argument_filters={"certificateId": certificate_id.bytes}
            )
        return self._event(logs[0]) if logs else None

    # --- Writing ---

    def _register(self, certificate_id, document_hash):
        return self.contract.functions.registerCertificate(certificate_id.bytes, bytes.fromhex(document_hash))

    def _revoke(self, certificate_id):
        return self.contract.functions.revokeCertificate(certificate_id.bytes)

    def send_registration(self, account, certificate_id, document_hash):
        return self._send(self._register(certificate_id, document_hash), account)

    def send_revocation(self, account, certificate_id):
        return self._send(self._revoke(certificate_id), account)

    def unsigned_registration(self, sender, certificate_id, document_hash):
        return self._unsigned(self._register(certificate_id, document_hash), sender)

    def unsigned_revocation(self, sender, certificate_id):
        return self._unsigned(self._revoke(certificate_id), sender)

    def authorize_university(self, address):
        if not self.is_authorized(address):
            self.wait(self._send(self.contract.functions.authorizeUniversity(address), self._owner()))

    def deauthorize_university(self, address):
        if self.is_authorized(address):
            self.wait(self._send(self.contract.functions.deauthorizeUniversity(address), self._owner()))

    def fund(self, address):
        """Give a server-held development wallet play money for its transaction fees."""
        owner = self._owner()
        with self._guard():
            transaction = {
                "from": owner.address,
                "to": address,
                "value": Web3.to_wei(settings.MANAGED_WALLET_FUNDING_ETH, "ether"),
                "gas": 21000,
                "gasPrice": self.w3.eth.gas_price,
                "nonce": self.w3.eth.get_transaction_count(owner.address, "pending"),
                "chainId": settings.BLOCKCHAIN_CHAIN_ID,
            }
            digest = self.w3.eth.send_raw_transaction(owner.sign_transaction(transaction).raw_transaction)
        self.wait(_hex(digest))

    def _owner(self):
        return Account.from_key(settings.REGISTRY_OWNER_PRIVATE_KEY)

    def _send(self, call, account):
        """Sign locally and broadcast. A call the contract would refuse fails here, before being sent."""
        with self._guard():
            transaction = call.build_transaction(
                {
                    "from": account.address,
                    "nonce": self.w3.eth.get_transaction_count(account.address, "pending"),
                    "chainId": settings.BLOCKCHAIN_CHAIN_ID,
                }
            )
            digest = _hex(self.w3.eth.send_raw_transaction(account.sign_transaction(transaction).raw_transaction))
        logger.info("Sent %s from %s: %s", call.fn_name, account.address, digest)
        return digest

    def _unsigned(self, call, sender):
        """A transaction for the browser wallet (MetaMask) to sign. Fees and nonce are the wallet's job."""
        with self._guard():
            gas = call.estimate_gas({"from": sender})
            return {
                "from": sender,
                "to": self.address,
                "data": call._encode_transaction_data(),
                "gas": hex(gas * 12 // 10),
                "chainId": hex(settings.BLOCKCHAIN_CHAIN_ID),
            }

    def wait(self, transaction_hash):
        with self._guard():
            try:
                receipt = self.w3.eth.wait_for_transaction_receipt(
                    transaction_hash, timeout=settings.BLOCKCHAIN_TIMEOUT, poll_latency=0.2
                )
            except (TimeExhausted, TransactionNotFound) as error:
                raise TransactionPending("The transaction is not confirmed yet. Check again in a moment.") from error
        if receipt["status"] != 1:
            raise TransactionRejected("The transaction was reverted by the contract.")
        return receipt

    def wait_for_event(self, name, transaction_hash, certificate_id: UUID) -> ChainEvent:
        """Wait for a transaction and return the event our contract emitted for this certificate."""
        receipt = self.wait(transaction_hash)
        for log in self.contract.events[name]().process_receipt(receipt, errors=DISCARD):
            # Another contract could emit a look-alike event, so the emitting address matters.
            if log["address"] == self.address and bytes(log["args"]["certificateId"]) == certificate_id.bytes:
                return self._event(log)
        raise TransactionRejected("This transaction does not concern this certificate.")

    @staticmethod
    def _event(log):
        args = log["args"]
        return ChainEvent(
            transaction_hash=_hex(log["transactionHash"]),
            block_number=log["blockNumber"],
            certificate_id=UUID(bytes=bytes(args["certificateId"])),
            issuer=args["issuer"],
            timestamp=_time(args["issuedAt"] if "issuedAt" in args else args["revokedAt"]),
            document_hash=bytes(args["documentHash"]).hex() if "documentHash" in args else None,
        )


@lru_cache(maxsize=1)
def get_client() -> RegistryClient:
    return RegistryClient()
