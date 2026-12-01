# Blockchain Core Engine (BCE)

A research-grade Blockchain Core Engine implemented from first principles using Python 3.12.

BCE is engineered specifically for academic evaluation, research experimentation, and systems engineering education. It avoids opaque external blockchain frameworks (such as Ethereum, Hyperledger, Web3.py, or Ganache), ensuring that every cryptographic data structure, validation invariant, and consensus mechanism is transparently authored, tested, and analyzed.

---

## Key Features

1. **Deterministic Canonical Serialization:** Strict RFC 8259-compliant JSON serialization with lexicographical key sorting, compact delimiters, native UTF-8 encoding, float rejection, exact built-in type validation, safe integer limits $[-(2^{53}-1), 2^{53}-1]$, and circular reference rejection.
2. **Cryptographic Hashing:** Pure SHA-256 implementation separated from domain modeling. Preimages explicitly decouple stored block hashes from hashable headers (ADR-002).
3. **Block & Genesis Architecture:** Discrete `BlockHeader` and `Block` entities with deterministic, verifiable genesis block construction.
4. **Transaction Model & Digital Signatures:** Transactions authenticated using industry-standard ECDSA on the SECP256k1 curve with SHA-256 via the `cryptography` library.
5. **Merkle Trees & Inclusion Proofs:** Complete binary Merkle tree engine with odd-node duplication (Bitcoin standard), leaf hashing, and $O(\log N)$ logarithmic SPV inclusion proof generation and verification. Note: This engine implements Bitcoin-style duplication rather than RFC 6962; duplicate-leaf ambiguity is documented and mitigated via full-block transaction ID uniqueness checks.
6. **Proof of Work (PoW) Consensus:** Fixed leading-zero hexadecimal difficulty targeting, iterative nonce search, and mining performance profiling with consistent negative-difficulty rejection.
7. **Integrity Validation & Tamper Detection:** Strict invariant verification (`ChainValidator`) enforcing fixed-difficulty consensus, linkage corruption detection, header tampering, transaction amount alteration, timestamp non-monotonicity, and replay attacks with exact fault index localization.
8. **Persistent SQLite Storage:** Atomic relational database persistence for blocks, transactions, and pending transaction pools in a single transaction rollback boundary, with independent post-load cryptographic chain audit.
9. **Command-Line Interface (CLI):** Comprehensive `bce` CLI with 11 subcommands supporting human-readable tables, machine-readable JSON outputs, and console script entry point.
10. **In-Memory Multi-Node Synchronization:** Multi-node peer sync simulation implementing true Nakamoto consensus (greatest cumulative Proof of Work rule: $\sum 16^D$).
11. **Reproducible Research Evaluation:** 7 automated empirical experiments measuring hashing throughput, serialization latency, mining scaling, validation scaling, Merkle proofs, tamper sensitivity, and SQLite persistence.

---

## Architecture Overview

BCE follows a clean **src-layout** with strict separation of concerns across functional modules:

```
src/
└── bce/
    ├── core/           # Domain models: Block, BlockHeader, Transaction, PoW, Blockchain
    ├── crypto/         # Primitives: SHA-256, Canonical Serialization, Merkle Tree, ECDSA Signatures
    ├── validation/     # Integrity engine: ChainValidator, Tamper Detection, Invariants
    ├── storage/        # Persistence adapters: SQLite state storage & transaction management
    ├── application/    # Interfaces: CLI entry points
    └── network/        # In-Memory Node Sync & Nakamoto cumulative-work consensus resolution

tests/                  # Automated unit, boundary, and negative test suites (106 tests)
research/
    ├── experiments/    # Experiment runners (run_experiments.py)
    └── results/        # Raw empirical JSON benchmarks (Exp A through G)
docs/                   # Architectural Decision Records (ADRs) and research notes
```

---

## Technology Stack & Dependencies

* **Language:** Python 3.12+
* **Core Runtime:** Python Standard Library (`hashlib`, `json`, `dataclasses`, `sqlite3`, `typing`, `argparse`, `time`, `pathlib`)
* **Digital Signatures:** `cryptography>=42.0.0` (ECDSA on SECP256k1)
* **Testing:** Python standard library `unittest` (primary zero-dependency runner) and `pytest` (optional development runner)
* **Zero External Blockchain Frameworks:** Built entirely from first principles.

---

## Getting Started

### Prerequisites

* Python 3.12 or higher
* Git

### Installation

Clone the repository and install in editable mode:

```bash
# Clone the repository
git clone <repository-url>
cd blockchain-core-engine

# Optional: Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate       # Windows
source .venv/bin/activate    # Linux / macOS

# Install package dependencies
pip install -r requirements.txt
pip install -e .
```

---

## Command-Line Interface (CLI)

The `bce` CLI provides complete control over blockchain operations:

```bash
# 1. Initialize a new blockchain database
python -m bce.application.cli init --difficulty 1

# 2. Check blockchain status
python -m bce.application.cli status

# 3. Generate an ECDSA keypair for transaction signing
python -m bce.application.cli generate-keys --out alice.pem

# 4. Create and sign a transaction
python -m bce.application.cli create-transaction \
  --sender <alice_public_key_hex> \
  --receiver <bob_public_key_hex> \
  --amount 50 \
  --nonce 1 \
  --private-key alice.pem

# 5. Mine pending transactions into a new block
python -m bce.application.cli mine --miner <miner_public_key_hex>

# 6. List all blocks
python -m bce.application.cli list-blocks

# 7. Show block details by index
python -m bce.application.cli show-block --index 1

# 8. Validate complete chain integrity
python -m bce.application.cli validate

# 9. Verify Merkle inclusion proof for a transaction
python -m bce.application.cli verify-transaction --tx-id <tx_id_hex>

# 10. Export blockchain to JSON
python -m bce.application.cli export --out chain_backup.json

# 11. Import blockchain from JSON
python -m bce.application.cli import --file chain_backup.json --db restored.sqlite3
```

---

## Running Automated Tests

BCE ships with an extensive automated test suite covering all modules:

```bash
# Run complete test suite (106 tests)
python -m unittest discover -s tests -v
```

Test suite coverage:
* `test_environment.py`: Python runtime and standard library dependencies
* `test_crypto.py`: Canonical JSON serialization, integer limits, UTF-8, and raw SHA-256
* `test_merkle.py`: Merkle tree root computation, Bitcoin-style odd duplication, ambiguity regression, inclusion proofs
* `test_signatures.py`: ECDSA SECP256k1 key generation, signing, and verification
* `test_transaction.py`: Transaction serialization, hashing, amount bounds, and system txs
* `test_block.py`: BlockHeader, Block, and deterministic genesis block construction
* `test_pow.py`: Proof of Work nonce mining, leading-zero targeting, and negative difficulty rejection
* `test_blockchain.py`: Linear chain container, pending memory pool, and block appending
* `test_validation.py`: ChainValidator invariant checks, fixed-difficulty rules, and tamper detection
* `test_storage.py`: SQLite atomic multi-block persistence, atomic rollback, and post-load integrity audit
* `test_cli.py`: End-to-end CLI command workflows and console script binary invocations
* `test_network.py`: In-memory multi-node peer synchronization and Nakamoto cumulative work consensus

---

## Reproducible Research Evaluation

To execute the automated empirical benchmark suite and regenerate raw data in `research/results/`:

```bash
python research/run_experiments.py
```

### Empirical Summary

* **EXP-A (Hashing):** Throughput peaks at **1,422 MB/s** for 64 KB payloads; sub-microsecond latency for small headers.
* **EXP-B (Serialization):** Strict $O(N)$ linear scalability, processing over **384,000 records/second**.
* **EXP-C (Proof of Work):** Validates exponential scaling $16^D$ (mean hashes: $D=1 \to 13$, $D=2 \to 302$, $D=3 \to 7,911$, $D=4 \to 144,675$) at ~**105,000 H/s**.
* **EXP-D (Validation):** Audits complete chains in linear time ($O(B)$) at **~0.52 ms/block**.
* **EXP-E (Merkle Trees):** Inclusion proof verification executes in $O(\log N)$ ($<11$ microseconds) regardless of block size.
* **EXP-F (Tamper Detection):** **100% detection rate** across 5 corruption vectors with exact fault index localization.
* **EXP-G (Persistence):** Atomic SQLite block persistence and post-load reconstruction with full cryptographic verification across 61 blocks in **35.7 ms**.

Full empirical data tables and analysis are documented in [docs/research_notes.md](file:///c:/Users/NANDU/Downloads/blockchain-core-engine/docs/research_notes.md).

---

## Security & Limitations

* **Fixed-Difficulty Model:** This version uses a fixed-difficulty consensus rule. Every ordinary block must match the configured chain difficulty; dynamic difficulty adjustment (such as Bitcoin's 2016-block retargeting) is explicitly out of scope.
* **Single-Threaded Mining:** The reference Proof of Work consensus runs single-threaded for educational and research clarity.
* **Transaction Account Model:** Transactions authenticate signatures and maintain sequence nonces with cross-block duplicate transaction rejection. It does not implement a stateful balance ledger (UTXO pool or account state trie snapshots).
* **In-Memory Network Simulation:** The multi-node sync module (`bce.network.node`) is an in-memory simulation with direct object references designed to evaluate consensus and fork resolution; it does not implement a physical TCP/IP socket or libp2p network layer.
* **Bitcoin Merkle Tree Ambiguity:** Merkle trees duplicate the final node when a level is odd (Bitcoin standard). As documented in CVE-2012-2459, `[A, B, C]` and `[A, B, C, C]` produce identical roots; within BCE this is mitigated by intra-block duplicate transaction rejection during full block validation.
