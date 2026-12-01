"""Reproducible Research and Experimental Evaluation Suite for Blockchain Core Engine (BCE).

Executes Experiments A through G:
- Exp A: SHA-256 Hashing Throughput vs Input Size
- Exp B: Deterministic Canonical JSON Serialization Latency
- Exp C: Proof of Work Difficulty Scaling & Hashes to Solution
- Exp D: Chain Validation Latency vs Block Count
- Exp E: Merkle Tree Root Computation & Proof Verification Latency
- Exp F: Tamper Detection Sensitivity & Fault Localization
- Exp G: SQLite Persistence Storage and Reconstruction Latency
"""

import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

from bce.core.block import Block, BlockHeader, create_genesis_block
from bce.core.blockchain import Blockchain
from bce.core.pow import mine_block
from bce.core.transaction import Transaction
from bce.crypto.hashing import sha256_hex
from bce.crypto.merkle import (
    compute_merkle_root,
    generate_merkle_proof,
    verify_merkle_proof,
)
from bce.crypto.serialization import canonical_json_bytes
from bce.crypto.signatures import generate_key_pair
from bce.storage.database import BlockchainDatabase
from bce.validation.chain_validator import ChainValidator

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def get_system_metadata() -> Dict[str, Any]:
    """Captures runtime environment hardware and interpreter metadata."""
    return {
        "python_version": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "timestamp_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def run_experiment_a() -> Dict[str, Any]:
    """Experiment A: Hashing performance across input sizes."""
    print("Running Experiment A: Hashing Throughput vs Payload Size...")
    sizes_bytes = [16, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048576]
    trials = 50
    data_points = []

    for size in sizes_bytes:
        payload = b"x" * size
        # Warmup
        sha256_hex(payload)

        start = time.perf_counter()
        for _ in range(trials):
            sha256_hex(payload)
        elapsed = time.perf_counter() - start

        avg_latency_us = (elapsed / trials) * 1_000_000
        throughput_mb_s = (size * trials / elapsed) / (1024 * 1024)

        data_points.append({
            "size_bytes": size,
            "avg_latency_microseconds": round(avg_latency_us, 2),
            "throughput_mb_s": round(throughput_mb_s, 2),
        })

    result = {
        "experiment": "EXP-A: Hashing Performance",
        "description": "Evaluates SHA-256 latency and throughput across exponential byte payload sizes.",
        "trials_per_size": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_a_hashing.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_b() -> Dict[str, Any]:
    """Experiment B: Canonical Serialization Performance."""
    print("Running Experiment B: Canonical Serialization Latency...")
    element_counts = [1, 5, 20, 50, 100, 250, 500]
    trials = 30
    data_points = []

    for count in element_counts:
        # Build payload with `count` structured transaction records
        sample_data = {
            "batch_id": "batch_001",
            "items": [
                {
                    "amount": i * 10,
                    "nonce": i,
                    "receiver": f"recipient_address_{i:04d}",
                    "sender": f"sender_address_{i:04d}",
                    "timestamp": 1700000000 + i,
                }
                for i in range(count)
            ],
        }

        # Warmup
        canonical_json_bytes(sample_data)

        start = time.perf_counter()
        for _ in range(trials):
            canonical_json_bytes(sample_data)
        elapsed = time.perf_counter() - start

        avg_latency_ms = (elapsed / trials) * 1000
        serialized_size = len(canonical_json_bytes(sample_data))

        data_points.append({
            "transaction_count": count,
            "serialized_size_bytes": serialized_size,
            "avg_latency_ms": round(avg_latency_ms, 3),
            "records_per_second": round(count / (elapsed / trials), 1),
        })

    result = {
        "experiment": "EXP-B: Canonical Serialization Performance",
        "description": "Measures canonical JSON serialization latency as transaction list sizes scale.",
        "trials_per_size": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_b_serialization.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_c() -> Dict[str, Any]:
    """Experiment C: Mining Difficulty vs Hashes & Duration."""
    print("Running Experiment C: Proof of Work Difficulty Scaling...")
    difficulties = [1, 2, 3, 4]
    trials = 5
    data_points = []

    for diff in difficulties:
        hashes_list = []
        durations_list = []

        for trial in range(trials):
            header = BlockHeader(
                index=trial + 1,
                previous_hash="0" * 64,
                timestamp=1700000000 + trial * 10,
                merkle_root="f" * 64,
                difficulty=diff,
                nonce=0,
            )
            block = Block(header=header, transactions=[])
            mined_block, hashes, elapsed = mine_block(block, max_iterations=50_000_000)
            hashes_list.append(hashes)
            durations_list.append(elapsed)

        mean_hashes = sum(hashes_list) / len(hashes_list)
        mean_duration = sum(durations_list) / len(durations_list)
        mean_hashrate = mean_hashes / mean_duration if mean_duration > 0 else 0

        data_points.append({
            "difficulty": diff,
            "theoretical_expected_hashes": 16**diff,
            "mean_hashes_computed": round(mean_hashes, 1),
            "mean_duration_seconds": round(mean_duration, 4),
            "mean_hashrate_h_s": round(mean_hashrate, 1),
        })

    result = {
        "experiment": "EXP-C: Proof of Work Difficulty Scaling",
        "description": "Quantifies average hashes and latency required to find solutions as difficulty increments.",
        "trials_per_difficulty": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_c_mining_difficulty.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_d() -> Dict[str, Any]:
    """Experiment D: Chain Validation Latency vs Block Count."""
    print("Running Experiment D: Chain Validation vs Block Count...")
    block_sizes = [5, 15, 30, 60, 100]
    priv_alice, pub_alice = generate_key_pair()
    priv_miner, pub_miner = generate_key_pair()

    # Pre-generate blocks
    bc = Blockchain(difficulty=1)
    for i in range(1, max(block_sizes) + 1):
        tx = Transaction(pub_alice, pub_miner, 10 + i, 1700000000 + i * 10, i)
        tx.sign(priv_alice)
        bc.add_transaction(tx)
        bc.mine_pending_transactions(pub_miner, 1700000000 + i * 10)

    data_points = []
    trials = 10

    for count in block_sizes:
        subchain = bc.chain[:count + 1]  # Include genesis + count blocks
        start = time.perf_counter()
        for _ in range(trials):
            val = ChainValidator.validate(subchain)
            assert val.is_valid
        elapsed = time.perf_counter() - start

        avg_latency_ms = (elapsed / trials) * 1000
        data_points.append({
            "block_count": count + 1,
            "avg_validation_latency_ms": round(avg_latency_ms, 3),
            "time_per_block_ms": round(avg_latency_ms / (count + 1), 4),
        })

    result = {
        "experiment": "EXP-D: Chain Validation Scalability",
        "description": "Measures full cryptographic audit time across linear blockchain depths.",
        "trials": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_d_chain_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_e() -> Dict[str, Any]:
    """Experiment E: Merkle Tree Root Computation & Proof Verification."""
    print("Running Experiment E: Merkle Root and Inclusion Proofs...")
    leaf_counts = [2, 8, 32, 128, 512, 1024]
    data_points = []
    trials = 20

    for count in leaf_counts:
        leaves = [sha256_hex(f"tx_data_{i}") for i in range(count)]

        # Root computation
        start = time.perf_counter()
        for _ in range(trials):
            root = compute_merkle_root(leaves)
        root_elapsed = time.perf_counter() - start
        avg_root_time_ms = (root_elapsed / trials) * 1000

        # Proof generation & verification for middle leaf
        target_idx = count // 2
        proof = generate_merkle_proof(leaves, target_idx)

        start = time.perf_counter()
        for _ in range(trials):
            is_valid = verify_merkle_proof(leaves[target_idx], proof, root)
            assert is_valid
        verify_elapsed = time.perf_counter() - start
        avg_verify_time_us = (verify_elapsed / trials) * 1_000_000

        data_points.append({
            "leaf_count": count,
            "merkle_tree_depth": len(proof),
            "root_generation_ms": round(avg_root_time_ms, 4),
            "proof_steps": len(proof),
            "proof_verification_us": round(avg_verify_time_us, 2),
        })

    result = {
        "experiment": "EXP-E: Merkle Tree Scalability",
        "description": "Evaluates logarithmic proof verification efficiency compared to linear root generation.",
        "trials": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_e_merkle_trees.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_f() -> Dict[str, Any]:
    """Experiment F: Tamper Detection Sensitivity & Fault Localization."""
    print("Running Experiment F: Tamper Detection & Fault Localization...")
    priv_alice, pub_alice = generate_key_pair()
    priv_miner, pub_miner = generate_key_pair()

    bc = Blockchain(difficulty=1)
    for i in range(1, 4):
        tx = Transaction(pub_alice, pub_miner, 15 + i, 1700000000 + i * 10, i)
        tx.sign(priv_alice)
        bc.add_transaction(tx)
        bc.mine_pending_transactions(pub_miner, 1700000000 + i * 10)

    # 5 Corruption vectors
    vectors = [
        {
            "vector": "Transaction Amount Tamper",
            "apply": lambda chain: setattr(chain[2].transactions[1], "amount", 999999),
            "expected_fault_block": 2,
        },
        {
            "vector": "Stored Block Hash Tamper",
            "apply": lambda chain: setattr(chain[1], "block_hash", "0" * 64),
            "expected_fault_block": 1,
        },
        {
            "vector": "Previous Hash Linkage Tamper",
            "apply": lambda chain: (
                setattr(chain[3].header, "previous_hash", "f" * 64),
                setattr(chain[3], "block_hash", chain[3].header.compute_hash()),
            ),
            "expected_fault_block": 3,
        },
        {
            "vector": "Timestamp Monotonicity Inversion",
            "apply": lambda chain: (
                setattr(chain[2].header, "timestamp", chain[1].header.timestamp - 500),
                setattr(chain[2], "block_hash", chain[2].header.compute_hash()),
            ),
            "expected_fault_block": 2,
        },
        {
            "vector": "Nonce / PoW Invalidation",
            "apply": lambda chain: (
                setattr(chain[1].header, "nonce", 99999999),
                setattr(chain[1], "block_hash", chain[1].header.compute_hash()),
            ),
            "expected_fault_block": 1,
        },
    ]

    results_data = []
    for vec in vectors:
        # Clone chain
        test_chain = [Block.from_dict(b.to_dict()) for b in bc.chain]
        vec["apply"](test_chain)
        val = ChainValidator.validate(test_chain)

        detected = not val.is_valid
        fault_matches = val.fault_index == vec["expected_fault_block"]

        results_data.append({
            "vector": vec["vector"],
            "detected": detected,
            "detected_fault_index": val.fault_index,
            "expected_fault_index": vec["expected_fault_block"],
            "error_message": val.error,
            "status": "PASS" if detected and fault_matches else "FAIL",
        })

    result = {
        "experiment": "EXP-F: Tamper Detection Sensitivity",
        "description": "Tests validation engine against 5 targeted corruption vectors and confirms fault localization.",
        "results": results_data,
    }
    (RESULTS_DIR / "exp_f_tamper_detection.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_experiment_g() -> Dict[str, Any]:
    """Experiment G: Persistence Storage and Reconstruction Latency."""
    print("Running Experiment G: SQLite Persistence & Chain Reconstruction...")
    chain_sizes = [5, 15, 30, 60]
    priv_alice, pub_alice = generate_key_pair()
    priv_miner, pub_miner = generate_key_pair()

    data_points = []
    trials = 5

    for size in chain_sizes:
        bc = Blockchain(difficulty=1)
        for i in range(1, size + 1):
            tx = Transaction(pub_alice, pub_miner, 10 + i, 1700000000 + i * 10, i)
            tx.sign(priv_alice)
            bc.add_transaction(tx)
            bc.mine_pending_transactions(pub_miner, 1700000000 + i * 10)

        # Measure Save
        save_times = []
        load_times = []
        db_file_sizes = []

        for _ in range(trials):
            temp_db = tempfile.mktemp(suffix=".sqlite3")
            db = BlockchainDatabase(temp_db)

            # Measure save
            t0 = time.perf_counter()
            db.save_chain(bc)
            t_save = time.perf_counter() - t0
            save_times.append(t_save)

            file_size = os.path.getsize(temp_db)
            db_file_sizes.append(file_size)

            # Measure load with full verification
            t1 = time.perf_counter()
            loaded = db.load_chain(verify_integrity=True)
            t_load = time.perf_counter() - t1
            load_times.append(t_load)
            assert loaded.is_valid()

            db.close()
            try:
                os.remove(temp_db)
            except OSError:
                pass

        avg_save_ms = (sum(save_times) / len(save_times)) * 1000
        avg_load_ms = (sum(load_times) / len(load_times)) * 1000
        avg_db_kb = (sum(db_file_sizes) / len(db_file_sizes)) / 1024

        data_points.append({
            "block_count": size + 1,
            "avg_db_size_kb": round(avg_db_kb, 1),
            "avg_save_time_ms": round(avg_save_ms, 2),
            "avg_reconstruction_time_ms": round(avg_load_ms, 2),
        })

    result = {
        "experiment": "EXP-G: Persistence and Reconstruction Scalability",
        "description": "Quantifies SQLite persistence write latency and post-load reconstruction verification time.",
        "trials": trials,
        "data": data_points,
    }
    (RESULTS_DIR / "exp_g_persistence.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main() -> None:
    print("=" * 70)
    print("Blockchain Core Engine (BCE) - Comprehensive Research Experiment Suite")
    print("=" * 70)

    metadata = get_system_metadata()
    print(f"Platform: {metadata['platform']}")
    print(f"Python:   {metadata['python_version'].split()[0]}")
    print(f"Date:     {metadata['timestamp_iso']}\n")

    res_a = run_experiment_a()
    res_b = run_experiment_b()
    res_c = run_experiment_c()
    res_d = run_experiment_d()
    res_e = run_experiment_e()
    res_f = run_experiment_f()
    res_g = run_experiment_g()

    summary = {
        "system_metadata": metadata,
        "experiments": {
            "exp_a": res_a,
            "exp_b": res_b,
            "exp_c": res_c,
            "exp_d": res_d,
            "exp_e": res_e,
            "exp_f": res_f,
            "exp_g": res_g,
        },
    }

    (RESULTS_DIR / "summary_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nAll experiments completed successfully! Raw results persisted in research/results/.")


if __name__ == "__main__":
    main()
