import logging

from blockchain import keystore
from blockchain.client import get_client

from .models import University

logger = logging.getLogger("certichain.universities")


def approve(university):
    """Give a university its issuing right: create its wallet if the server holds it, then authorize it on-chain."""
    client = get_client()
    client.status()  # fail before creating anything if the chain is down
    if university.signs_on_server and not university.wallet_address:
        university.wallet_address = keystore.create_wallet()
        university.save(update_fields=["wallet_address"])
    if client.balance(university.wallet_address) == 0:  # play money, so that it can pay transaction fees
        client.fund(university.wallet_address)
    client.authorize_university(university.wallet_address)
    university.status = University.Status.APPROVED
    university.save(update_fields=["status"])
    logger.info("University %s approved with wallet %s", university.pk, university.wallet_address)


def suspend(university):
    """Withdraw the issuing right. Certificates already issued remain verifiable."""
    if university.wallet_address:
        get_client().deauthorize_university(university.wallet_address)
    university.status = University.Status.SUSPENDED
    university.save(update_fields=["status"])
    logger.info("University %s suspended", university.pk)
