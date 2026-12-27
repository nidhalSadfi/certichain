"""University wallets held by the server, stored in the database as password-encrypted Ethereum keystores."""
from django.conf import settings
from eth_account import Account

from .models import ServerWallet

# The passphrase is a long random value, not something a person chose, so it does not need a slow, memory-hungry
# key derivation to resist guessing. The default would take many seconds on a small server.
SCRYPT_COST = 2**14


def create_wallet():
    """Create a wallet, save it encrypted and return its address. The key is never returned or logged."""
    account = Account.create()
    ServerWallet.objects.create(
        address=account.address,
        keystore=Account.encrypt(account.key, settings.KEYSTORE_PASSPHRASE, kdf="scrypt", iterations=SCRYPT_COST),
    )
    return account.address


def load_account(address):
    wallet = ServerWallet.objects.get(address=address)
    return Account.from_key(Account.decrypt(wallet.keystore, settings.KEYSTORE_PASSPHRASE))
