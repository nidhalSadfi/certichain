import logging

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

from blockchain.exceptions import BlockchainUnavailable, TransactionPending, TransactionRejected

logger = logging.getLogger("certichain.api")


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This action is not possible in the current state."
    default_code = "conflict"


def api_exception_handler(exc, context):
    """Turn blockchain failures into clear JSON answers; leave everything else to DRF."""
    if isinstance(exc, BlockchainUnavailable):
        logger.error("Blockchain unavailable: %s", exc)
        return Response(
            {"detail": "The blockchain network cannot be reached right now. Try again shortly.", "code": "chain_unavailable"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    if isinstance(exc, TransactionPending):
        return Response({"detail": str(exc), "code": "transaction_pending"}, status=status.HTTP_202_ACCEPTED)
    if isinstance(exc, TransactionRejected):
        logger.warning("Transaction rejected: %s", exc)
        return Response({"detail": str(exc), "code": "transaction_rejected"}, status=status.HTTP_409_CONFLICT)
    return exception_handler(exc, context)
