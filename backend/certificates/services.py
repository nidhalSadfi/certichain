"""Issuing and revoking certificates.

The blockchain decides: a certificate only becomes ISSUED or REVOKED here after the matching contract
event has been read back. Every step can be repeated safely if the server or browser stops halfway.

Functions return an unsigned transaction when the university signs with its own wallet, else None.
"""
import logging

from django.core.files.base import ContentFile
from django.db import transaction

from blockchain import keystore
from blockchain.client import get_client
from blockchain.exceptions import TransactionRejected
from config.exceptions import Conflict
from universities.models import University

from . import pdf
from .models import Certificate, RevocationRecord

logger = logging.getLogger("certichain.certificates")


def _send_with_server_wallet(university, send):
    """Sign with the server-held wallet. The row lock stops two requests from using the same nonce."""
    with transaction.atomic():
        University.objects.select_for_update().get(pk=university.pk)
        return send(keystore.load_account(university.wallet_address))


# --- Issuance ---


def create_certificate(student, data, upload_bytes=None):
    """Store the document and its hash. Nothing is on the blockchain until register() has run."""
    get_client().status()  # do not create a record that cannot be registered
    certificate = Certificate(student=student, university=student.university, holder_name=student.full_name, **data)
    content = upload_bytes if upload_bytes is not None else pdf.generate_pdf(certificate)
    certificate.sha256 = pdf.sha256(content)
    if Certificate.objects.filter(sha256=certificate.sha256).exists():
        raise Conflict("This exact document has already been used for a certificate.")
    with transaction.atomic():
        certificate.document.save("certificate.pdf", ContentFile(content), save=False)
        certificate.save()
    return certificate


def register(certificate, transaction_hash=None):
    """Put the certificate on the blockchain, or finish a registration that was interrupted."""
    if certificate.is_on_chain:
        raise Conflict("This certificate is already registered on the blockchain.")
    client = get_client()
    university = certificate.university

    try:
        if client.get_certificate(certificate.uuid):
            event = client.find_event("CertificateRegistered", certificate.uuid)
        else:
            if transaction_hash is None and certificate.transaction_hash:
                # Sent earlier but never confirmed: wait for it again, unless the network has forgotten it.
                if client.knows_transaction(certificate.transaction_hash):
                    transaction_hash = certificate.transaction_hash
            if transaction_hash is None and not university.signs_on_server:
                return client.unsigned_registration(university.wallet_address, certificate.uuid, certificate.sha256)
            if transaction_hash is None:
                transaction_hash = _send_with_server_wallet(
                    university, lambda account: client.send_registration(account, certificate.uuid, certificate.sha256)
                )
                certificate.transaction_hash = transaction_hash
                certificate.status = Certificate.Status.PENDING
                certificate.save(update_fields=["transaction_hash", "status"])
            event = client.wait_for_event("CertificateRegistered", transaction_hash, certificate.uuid)
        if event.document_hash != certificate.sha256 or event.issuer != university.wallet_address:
            raise TransactionRejected("The blockchain entry does not match this certificate.")
    except TransactionRejected as error:
        certificate.status = Certificate.Status.FAILED
        certificate.failure_reason = str(error)[:255]
        certificate.transaction_hash = ""
        certificate.save(update_fields=["status", "failure_reason", "transaction_hash"])
        raise

    certificate.status = Certificate.Status.ISSUED
    certificate.failure_reason = ""
    certificate.transaction_hash = event.transaction_hash
    certificate.block_number = event.block_number
    certificate.issued_at = event.timestamp
    certificate.save(update_fields=["status", "failure_reason", "transaction_hash", "block_number", "issued_at"])
    logger.info("Certificate %s issued in %s", certificate.uuid, event.transaction_hash)
    return None


def discard(certificate):
    """Delete a certificate that never reached the blockchain."""
    client = get_client()
    if certificate.is_on_chain or client.get_certificate(certificate.uuid):
        raise Conflict("A certificate registered on the blockchain cannot be deleted. Revoke it instead.")
    if certificate.transaction_hash and client.knows_transaction(certificate.transaction_hash):
        raise Conflict("The registration of this certificate is still being confirmed.")
    document = certificate.document
    with transaction.atomic():
        certificate.delete()
        document.delete(save=False)


# --- Revocation ---


def revoke(certificate, reason, transaction_hash=None):
    if certificate.status == Certificate.Status.REVOKED:
        raise Conflict("This certificate is already revoked.")
    if certificate.status != Certificate.Status.ISSUED:
        raise Conflict("Only an issued certificate can be revoked.")
    client = get_client()
    university = certificate.university
    on_chain = client.get_certificate(certificate.uuid)

    if on_chain and on_chain.revoked:
        event = client.find_event("CertificateRevoked", certificate.uuid)
    else:
        if transaction_hash is None and not university.signs_on_server:
            return client.unsigned_revocation(university.wallet_address, certificate.uuid)
        if transaction_hash is None:
            transaction_hash = _send_with_server_wallet(
                university, lambda account: client.send_revocation(account, certificate.uuid)
            )
        event = client.wait_for_event("CertificateRevoked", transaction_hash, certificate.uuid)

    with transaction.atomic():
        certificate.status = Certificate.Status.REVOKED
        certificate.save(update_fields=["status"])
        RevocationRecord.objects.create(
            certificate=certificate,
            university=university,
            reason=reason,
            transaction_hash=event.transaction_hash,
            block_number=event.block_number,
            revoked_at=event.timestamp,
        )
    logger.info("Certificate %s revoked in %s", certificate.uuid, event.transaction_hash)
    return None


