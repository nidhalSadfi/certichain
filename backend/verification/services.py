"""Public verification.

An ID that exists proves nothing by itself. A certificate is VALID only when it is registered on the
blockchain, by the wallet of the university we show, is not revoked, and the document's SHA-256 matches.
"""
import logging
from uuid import UUID

from blockchain.client import ChainStatus, get_client
from certificates.models import Certificate
from certificates.pdf import sha256

from .models import VerificationLog

logger = logging.getLogger("certichain.verification")
Result = VerificationLog.Result

MESSAGES = {
    "unknown": "No certificate with this ID exists in the registry or on the blockchain.",
    "no_record": "The blockchain knows this ID, but the platform has no certificate for it.",
    "not_registered": "This certificate was never confirmed on the blockchain.",
    "wrong_issuer": "The blockchain entry was not signed by the university shown on the record.",
    "document_missing": "The registry's copy is unavailable. Upload the document you received to check it.",
    "revoked": "The university has withdrawn this certificate. It must not be accepted.",
    "uploaded_differs": "The document you uploaded is not the one the university registered. It has been modified or replaced.",
    "stored_differs": "The registry's copy no longer matches the blockchain. Upload the document you received to check it.",
    "uploaded_matches": "The document you uploaded is identical to the one the university registered.",
    "stored_matches": "The certificate is registered, in force, and the registry's copy is intact.",
}


def masked_name(name):
    """'Amira Ben Salah' becomes 'Amira B. S.': enough to recognise a candidate, not to look a person up."""
    first, *rest = name.split()
    return " ".join([first, *(f"{part[0]}." for part in rest)])


def _stored_hash(certificate):
    try:
        with certificate.document.open("rb") as stream:
            return sha256(stream.read())
    except FileNotFoundError:
        logger.error("Stored document missing for %s", certificate.uuid)
        return None


def _decide(certificate, entry, computed, uploaded, client, certificate_id):
    """Return (result, message key)."""
    if certificate is None:
        return (Result.INVALID, "no_record") if entry else (Result.NOT_FOUND, "unknown")
    if entry is None:
        return Result.INVALID, "not_registered"
    if entry.issuer != certificate.university.wallet_address:
        return Result.INVALID, "wrong_issuer"
    if entry.revoked:
        return Result.REVOKED, "revoked"
    if computed is None:
        return Result.INVALID, "document_missing"
    # The contract makes the final comparison, not this server.
    if client.verify(certificate_id, computed) != ChainStatus.VALID:
        return Result.TAMPERED, "uploaded_differs" if uploaded else "stored_differs"
    return Result.VALID, "uploaded_matches" if uploaded else "stored_matches"


def verify(certificate_id: UUID, source, document: bytes | None = None) -> dict:
    client = get_client()
    certificate = Certificate.objects.select_related("university").filter(uuid=certificate_id).first()
    entry = client.get_certificate(certificate_id)
    uploaded = document is not None
    computed = sha256(document) if uploaded else (_stored_hash(certificate) if certificate and entry else None)

    result, key = _decide(certificate, entry, computed, uploaded, client, certificate_id)
    VerificationLog.objects.create(
        certificate=certificate, result=result, source=VerificationLog.Source.UPLOAD if uploaded else source
    )

    answer = {
        "certificate_id": str(certificate_id),
        "result": result.value,
        "reason": key,
        "message": MESSAGES[key],
        "document_source": "uploaded" if uploaded else "registry",
        "checks": None,
        "certificate": None,
        "blockchain": None,
    }
    if entry and certificate:
        answer["checks"] = {
            "registered": True,
            "issuer_matches": entry.issuer == certificate.university.wallet_address,
            "document_matches": None if computed is None else computed == entry.document_hash,
            "not_revoked": not entry.revoked,
        }
        answer["blockchain"] = {
            "contract_address": client.address,
            "issuer": entry.issuer,
            "registered_hash": entry.document_hash,
            "computed_hash": computed,
            "issued_at": entry.issued_at,
            "revoked_at": entry.revoked_at,
            "transaction_hash": certificate.transaction_hash,
            "block_number": certificate.block_number,
        }
        if answer["checks"]["issuer_matches"]:
            answer["certificate"] = {
                "holder": masked_name(certificate.holder_name),
                "university": certificate.university.name,
                "degree_title": certificate.degree_title,
                "field_of_study": certificate.field_of_study,
                "graduation_date": certificate.graduation_date,
            }
    return answer
