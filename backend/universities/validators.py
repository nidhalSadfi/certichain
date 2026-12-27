from django.core.exceptions import ValidationError
from web3 import Web3


def normalize_wallet(address):
    """Return the checksummed form of an Ethereum address, or raise ValidationError."""
    address = (address or "").strip()
    if not Web3.is_address(address) or not address.lower().startswith("0x"):
        raise ValidationError("Enter a valid Ethereum address (0x followed by 40 characters).")
    if int(address, 16) == 0:
        raise ValidationError("The zero address cannot be used.")
    return Web3.to_checksum_address(address)
