import uuid

from django.test import SimpleTestCase, override_settings

from blockchain.client import RegistryClient, get_client
from blockchain.exceptions import BlockchainUnavailable


class ClientTests(SimpleTestCase):
    def test_status_is_public(self):
        response = self.client.get("/api/blockchain/status/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["contract_address"], get_client().address)

    def test_unknown_certificate(self):
        self.assertIsNone(get_client().get_certificate(uuid.uuid4()))
        self.assertIsNone(get_client().find_event("CertificateRegistered", uuid.uuid4()))

    @override_settings(BLOCKCHAIN_RPC_URL="http://127.0.0.1:1")
    def test_unreachable_node(self):
        with self.assertRaises(BlockchainUnavailable):
            RegistryClient().status()

    def test_missing_contract_is_reported_as_unavailable(self):
        client = RegistryClient()
        client.contract = client.w3.eth.contract(address="0x" + "11" * 20, abi=client.contract.abi)
        with self.assertRaises(BlockchainUnavailable):
            client.get_certificate(uuid.uuid4())


class RpcTests(SimpleTestCase):
    """The public address of the chain, used by browser wallets."""

    def rpc(self, body):
        return self.client.post("/api/blockchain/rpc/", body, content_type="application/json").json()

    def call(self, method, *params):
        return {"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}

    def test_wallet_methods_work_alone_and_in_a_batch(self):
        self.assertEqual(int(self.rpc(self.call("eth_chainId"))["result"], 16), get_client().w3.eth.chain_id)
        self.assertEqual(len(self.rpc([self.call("eth_blockNumber"), self.call("net_version")])), 2)

    def test_node_administration_is_out_of_reach(self):
        before = get_client().status()["block_number"]
        for method in ("evm_mine", "evm_setAccountBalance", "miner_stop", "personal_listAccounts", "eth_sendTransaction", None):
            self.assertEqual(self.rpc(self.call(method))["error"]["code"], -32601)
            self.assertEqual(self.rpc([self.call("eth_chainId"), self.call(method)])["error"]["code"], -32601)
        self.assertEqual(get_client().status()["block_number"], before)

    def test_malformed_requests(self):
        for body in ([], ["eth_chainId"], [self.call("eth_chainId")] * 21):
            self.assertEqual(self.rpc(body)["error"]["code"], -32600)


class ThrottleTests(SimpleTestCase):
    def test_a_forged_forwarding_header_does_not_change_the_visitor(self):
        from rest_framework.test import APIRequestFactory

        from config.throttling import ClientThrottle

        request = APIRequestFactory().get("/", headers={"X-Forwarded-For": "6.6.6.6", "CF-Connecting-IP": "41.1.1.1"})
        with override_settings(CLIENT_IP_HEADER="CF-Connecting-IP"):
            self.assertEqual(ClientThrottle().get_ident(request), "41.1.1.1")
