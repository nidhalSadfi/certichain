from django.db import models


class ServerWallet(models.Model):
    """The key of a university wallet held by the server, as a password-encrypted Ethereum keystore."""

    address = models.CharField(max_length=42, primary_key=True)
    keystore = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.address


class ChainBlock(models.Model):
    """Journal of the hosted chain, written and replayed by hosting/chain.js. Unused by the local Ganache."""

    number = models.PositiveBigIntegerField(primary_key=True)
    timestamp = models.PositiveBigIntegerField()
    transactions = models.JSONField(help_text="Signed transactions, exactly as they were sent")

    class Meta:
        ordering = ["number"]
