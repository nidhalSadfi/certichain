class BlockchainError(Exception):
    pass


class BlockchainUnavailable(BlockchainError):
    """The node or the contract cannot be reached."""


class TransactionRejected(BlockchainError):
    """The contract refused the transaction. The message is safe to show to users."""


class TransactionPending(BlockchainError):
    """The transaction was sent but is not mined yet."""
