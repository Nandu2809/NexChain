"""Unit tests for multi-node network synchronization and Nakamoto consensus resolution."""

import unittest

from bce.core.block import Block, BlockHeader
from bce.core.transaction import Transaction
from bce.crypto.merkle import compute_merkle_root
from bce.crypto.signatures import generate_key_pair
from bce.network.node import Node, calculate_cumulative_work


class TestNetworkSynchronization(unittest.TestCase):
    """Verifies peer registration, transaction broadcast, block broadcast, and fork resolution."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.priv_alice, cls.pub_alice = generate_key_pair()
        cls.priv_bob, cls.pub_bob = generate_key_pair()

    def test_peer_registration(self) -> None:
        """Registering peers creates bidirectional communication links."""
        node_a = Node("node_a")
        node_b = Node("node_b")

        node_a.register_peer(node_b)
        self.assertIn("node_b", node_a.peers)
        self.assertIn("node_a", node_b.peers)

    def test_transaction_broadcast(self) -> None:
        """Transactions broadcast by one node are received into peers' pending pools."""
        node_a = Node("node_a")
        node_b = Node("node_b")
        node_a.register_peer(node_b)

        tx = Transaction(self.pub_alice, self.pub_bob, 25, 1700000000, 1)
        tx.sign(self.priv_alice)

        received_count = node_a.broadcast_transaction(tx)
        self.assertEqual(received_count, 1)
        self.assertEqual(len(node_b.blockchain.pending_transactions), 1)

    def test_block_broadcast_and_synchronization(self) -> None:
        """Mined blocks broadcast to peers are accepted and advance peer chains."""
        node_a = Node("node_a", difficulty=1)
        node_b = Node("node_b", difficulty=1)
        node_a.register_peer(node_b)

        # Mine on node A
        mined_block, _, _ = node_a.blockchain.mine_pending_transactions("MINER_A")
        self.assertEqual(len(node_a.blockchain.chain), 2)

        # Broadcast to node B
        accepted_count = node_a.broadcast_block(mined_block)
        self.assertEqual(accepted_count, 1)
        self.assertEqual(len(node_b.blockchain.chain), 2)
        self.assertEqual(node_b.blockchain.latest_block.block_hash, mined_block.block_hash)

    def test_longest_chain_consensus_resolution(self) -> None:
        """When nodes diverge, the longest valid chain supersedes shorter chains."""
        node_fast = Node("node_fast", difficulty=1)
        node_slow = Node("node_slow", difficulty=1)

        # Fast node mines 3 blocks
        node_fast.blockchain.mine_pending_transactions("MINER_FAST", timestamp=1700000010)
        node_fast.blockchain.mine_pending_transactions("MINER_FAST", timestamp=1700000020)
        node_fast.blockchain.mine_pending_transactions("MINER_FAST", timestamp=1700000030)
        self.assertEqual(len(node_fast.blockchain.chain), 4)

        # Slow node has only 1 block mined
        node_slow.blockchain.mine_pending_transactions("MINER_SLOW", timestamp=1700000015)
        self.assertEqual(len(node_slow.blockchain.chain), 2)

        # Sync slow node with fast node
        synced = node_slow.sync_with_peer(node_fast)
        self.assertTrue(synced)
        self.assertEqual(len(node_slow.blockchain.chain), 4)
        self.assertEqual(node_slow.blockchain.latest_block.block_hash, node_fast.blockchain.latest_block.block_hash)
        self.assertTrue(node_slow.blockchain.is_valid())

    def test_invalid_peer_chain_rejected_during_sync(self) -> None:
        """If peer presents a longer chain with corrupted blocks, sync is rejected."""
        node_good = Node("good", difficulty=1)
        node_attacker = Node("attacker", difficulty=1)

        # Attacker creates 2 blocks but corrupts the stored hash of block 1
        node_attacker.blockchain.mine_pending_transactions("ATTACKER", timestamp=1700000010)
        node_attacker.blockchain.mine_pending_transactions("ATTACKER", timestamp=1700000020)
        node_attacker.blockchain.chain[1].block_hash = "deadbeef" * 8

        self.assertEqual(len(node_good.blockchain.chain), 1)
        synced = node_good.sync_with_peer(node_attacker)
        self.assertFalse(synced)
        self.assertEqual(len(node_good.blockchain.chain), 1)

    def test_cumulative_work_calculation(self) -> None:
        """Cumulative work excludes genesis block and sums 16**D for mined blocks."""
        node = Node("node", difficulty=2)
        # Genesis only
        self.assertEqual(calculate_cumulative_work(node.blockchain.chain), 0)

        # Mine 2 blocks at difficulty 2
        node.blockchain.mine_pending_transactions("MINER", timestamp=1700000010)
        node.blockchain.mine_pending_transactions("MINER", timestamp=1700000020)
        expected_work = (16 ** 2) + (16 ** 2)  # 256 + 256 = 512
        self.assertEqual(calculate_cumulative_work(node.blockchain.chain), expected_work)

    def test_longer_chain_with_lower_work_rejected(self) -> None:
        """A longer chain with less cumulative work must not replace a shorter, higher-work chain."""
        node_high_work = Node("high_work", difficulty=2)
        node_attacker = Node("attacker", difficulty=1)

        # High work node mines 1 block at difficulty 2 (work = 256, length = 2)
        node_high_work.blockchain.mine_pending_transactions("MINER_HIGH", timestamp=1700000010)
        self.assertEqual(calculate_cumulative_work(node_high_work.blockchain.chain), 256)
        self.assertEqual(len(node_high_work.blockchain.chain), 2)

        # Attacker mines 4 blocks at difficulty 1 (work = 4 * 16 = 64, length = 5)
        for i in range(1, 5):
            node_attacker.blockchain.mine_pending_transactions("ATTACKER", timestamp=1700000010 + i * 10)
        self.assertEqual(calculate_cumulative_work(node_attacker.blockchain.chain), 64)
        self.assertEqual(len(node_attacker.blockchain.chain), 5)

        # High work node attempts sync with attacker: must reject because 64 <= 256
        synced = node_high_work.sync_with_peer(node_attacker)
        self.assertFalse(synced)
        self.assertEqual(len(node_high_work.blockchain.chain), 2)
        self.assertEqual(calculate_cumulative_work(node_high_work.blockchain.chain), 256)

    def test_shorter_chain_with_greater_work_adopted(self) -> None:
        """A shorter chain with greater cumulative work must be adopted over a longer, lower-work chain."""
        node_low_work = Node("low_work", difficulty=1)
        node_high_work = Node("high_work", difficulty=2)

        # Low work node mines 3 blocks at difficulty 1 (work = 3 * 16 = 48, length = 4)
        for i in range(1, 4):
            node_low_work.blockchain.mine_pending_transactions("MINER_LOW", timestamp=1700000010 + i * 10)
        self.assertEqual(calculate_cumulative_work(node_low_work.blockchain.chain), 48)
        self.assertEqual(len(node_low_work.blockchain.chain), 4)

        # High work node mines 1 block at difficulty 2 (work = 1 * 256 = 256, length = 2)
        node_high_work.blockchain.mine_pending_transactions("MINER_HIGH", timestamp=1700000010)
        self.assertEqual(calculate_cumulative_work(node_high_work.blockchain.chain), 256)
        self.assertEqual(len(node_high_work.blockchain.chain), 2)

        # Low work node syncs with high work peer: shorter chain (2 blocks) beats longer chain (4 blocks) because 256 > 48
        synced = node_low_work.sync_with_peer(node_high_work)
        self.assertTrue(synced)
        self.assertEqual(len(node_low_work.blockchain.chain), 2)
        self.assertEqual(calculate_cumulative_work(node_low_work.blockchain.chain), 256)
        self.assertEqual(node_low_work.blockchain.difficulty, 2)
        self.assertTrue(node_low_work.blockchain.is_valid())

    def test_equal_cumulative_work_preserves_local_chain(self) -> None:
        """Chains with equal cumulative work must preserve the local chain."""
        node_a = Node("node_a", difficulty=1)
        node_b = Node("node_b", difficulty=1)

        node_a.blockchain.mine_pending_transactions("MINER_A", timestamp=1700000010)
        node_b.blockchain.mine_pending_transactions("MINER_B", timestamp=1700000010)

        self.assertEqual(calculate_cumulative_work(node_a.blockchain.chain), 16)
        self.assertEqual(calculate_cumulative_work(node_b.blockchain.chain), 16)

        initial_hash = node_a.blockchain.latest_block.block_hash
        synced = node_a.sync_with_peer(node_b)
        self.assertFalse(synced)
        self.assertEqual(node_a.blockchain.latest_block.block_hash, initial_hash)

    def test_zero_difficulty_longer_peer_chain_rejected(self) -> None:
        """A longer peer chain using difficulty 0 must be rejected by a positive-difficulty node."""
        node_pos = Node("pos", difficulty=1)
        node_zero = Node("zero", difficulty=0)

        for i in range(1, 5):
            node_zero.blockchain.mine_pending_transactions("MINER_Z", timestamp=1700000010 + i * 10)
        self.assertEqual(len(node_zero.blockchain.chain), 5)

        synced = node_pos.sync_with_peer(node_zero)
        self.assertFalse(synced)
        self.assertEqual(len(node_pos.blockchain.chain), 1)
        self.assertEqual(node_pos.blockchain.difficulty, 1)

    def test_higher_difficulty_node_rejects_lower_difficulty_even_with_more_blocks(self) -> None:
        """Receiving node enforces its own configured minimum difficulty regardless of peer block count."""
        node_strict = Node("strict", difficulty=2)
        node_weak = Node("weak", difficulty=1)

        # Strict node mines 1 block at D=2 (work = 256)
        node_strict.blockchain.mine_pending_transactions("MINER_S", timestamp=1700000010)
        # Weak peer mines 17 blocks at D=1 (cumulative work = 17 * 16 = 272 > 256)
        for i in range(1, 18):
            node_weak.blockchain.mine_pending_transactions("MINER_W", timestamp=1700000010 + i * 10)
        self.assertGreater(
            calculate_cumulative_work(node_weak.blockchain.chain),
            calculate_cumulative_work(node_strict.blockchain.chain),
        )

        # Strict node must reject peer because peer difficulty 1 < local configured difficulty 2
        synced = node_strict.sync_with_peer(node_weak)
        self.assertFalse(synced)
        self.assertEqual(len(node_strict.blockchain.chain), 2)
        self.assertEqual(node_strict.blockchain.difficulty, 2)

    def test_peer_chain_with_unexpected_difficulty_change_rejected(self) -> None:
        """Peer chain changing difficulty mid-chain is rejected during sync_with_peer."""
        node_local = Node("local", difficulty=1)
        node_bad_peer = Node("bad_peer", difficulty=2)

        node_bad_peer.blockchain.mine_pending_transactions("MINER_P", timestamp=1700000010)
        tip = node_bad_peer.blockchain.latest_block
        tx = Transaction("COINBASE", "MINER_P", 50, 1700000020, 2, None)
        bad_header = BlockHeader(
            index=2,
            previous_hash=tip.block_hash,
            timestamp=1700000020,
            merkle_root=compute_merkle_root([tx.tx_id]),
            difficulty=1,
            nonce=0,
        )
        # Force valid hash at wrong difficulty 1 into peer chain
        from bce.core.pow import mine_block
        bad_block, _, _ = mine_block(Block(header=bad_header, transactions=[tx]))
        node_bad_peer.blockchain.chain.append(bad_block)

        self.assertFalse(node_local.sync_with_peer(node_bad_peer))
        self.assertEqual(len(node_local.blockchain.chain), 1)


if __name__ == "__main__":
    unittest.main()
