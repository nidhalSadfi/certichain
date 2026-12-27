import requests
from django.conf import settings
from django.http import JsonResponse
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .client import get_client
from .exceptions import BlockchainUnavailable

# What a wallet needs. Node administration (evm_*, miner_*, debug_*, personal_*) stays out of reach.
RPC_METHODS = {
    "eth_blockNumber",
    "eth_call",
    "eth_chainId",
    "eth_estimateGas",
    "eth_feeHistory",
    "eth_gasPrice",
    "eth_getBalance",
    "eth_getBlockByHash",
    "eth_getBlockByNumber",
    "eth_getCode",
    "eth_getLogs",
    "eth_getTransactionByHash",
    "eth_getTransactionCount",
    "eth_getTransactionReceipt",
    "eth_maxPriorityFeePerGas",
    "eth_sendRawTransaction",
    "net_version",
    "web3_clientVersion",
}
MAX_BATCH = 20


class StatusView(APIView):
    """Public network status: chain, latest block and contract totals."""

    permission_classes = [AllowAny]
    throttle_scope = "verify"

    def get(self, request):
        return Response(get_client().status())


class RpcView(APIView):
    """The chain's public address for browser wallets. Transactions arrive already signed by the wallet."""

    authentication_classes = []  # nothing here depends on who is signed in, so no session and no CSRF token
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    throttle_scope = "rpc"

    def post(self, request):
        calls = request.data if isinstance(request.data, list) else [request.data]
        if not 1 <= len(calls) <= MAX_BATCH or not all(isinstance(call, dict) for call in calls):
            return self._error(None, -32600, "Invalid request")
        for call in calls:
            if call.get("method") not in RPC_METHODS:
                return self._error(call.get("id"), -32601, "This method is not available")
        try:
            answer = requests.post(settings.BLOCKCHAIN_RPC_URL, json=request.data, timeout=settings.BLOCKCHAIN_TIMEOUT)
            return JsonResponse(answer.json(), safe=False)
        except (requests.RequestException, ValueError) as error:
            raise BlockchainUnavailable(str(error)) from error

    @staticmethod
    def _error(identifier, code, message):
        return JsonResponse({"jsonrpc": "2.0", "id": identifier, "error": {"code": code, "message": message}})
