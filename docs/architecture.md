# Blockchain Core Engine (BCE) - Architecture Specification

## 1. System Philosophy and Objectives

The Blockchain Core Engine (BCE) is an educational, research-grade blockchain implementation developed from first principles in Python 3.12. The system adheres to strict foundational principles:

1. **Absolute Transparency:** No opaque third-party blockchain frameworks; all cryptographic primitives, data structures, state transitions, consensus algorithms, and persistence mechanics are explicitly authored and auditable.
2. **Deterministic State Computation:** Cryptographic hashing and block validation mandate byte-level deterministic serialization across diverse platforms.
3. **Decoupled Architecture:** Strict separation between domain state (`bce.core`), cryptographic hashing and signatures (`bce.crypto`), consensus mechanisms (`bce.core.pow`), validation logic (`bce.validation`), persistent storage (`bce.storage`), in-memory network simulation (`bce.network`), and command-line interfaces (`bce.application`).
4. **Research Reproducibility:** Standardized benchmarks for hashing, serialization, mining difficulty, chain validation, Merkle tree scaling, tamper detection, and SQLite persistence.

---

## 2. Module Boundaries & Architecture Diagram

```
                                +-----------------------------+
                                |       bce.application       |
                                |            (CLI)            |
                                +--------------+--------------+
                                               |
                                               v
                        +---------------------------------------------+
                        |                 bce.network                 |
                        |  (In-Memory Node Sync & Nakamoto Consensus) |
                        +----------------------+----------------------+
                                               |
                                               v
                                +-----------------------------+
                                |          bce.core           |
                                |  (Block, Transaction, PoW,  |
                                |         Blockchain)         |
                                +-------+--------------+------+
                                        |              |
                        +---------------+              +---------------+
                        v                                              v
          +---------------------------+                  +---------------------------+
          |        bce.crypto         |                  |      bce.validation       |
          |  (Canonical Serializer,   |                  |  (ChainValidator, Invariants|
          |   SHA-256, Merkle Trees,  |                  |   & Tamper Detection)     |
          |    ECDSA Signatures)      |                  |                           |
          +---------------------------+                  +---------------------------+
                        |                                              |
                        +---------------+              +---------------+
                                        |              |
                                        v              v
                                +-----------------------------+
                                |         bce.storage         |
                                |      (SQLite Database)      |
                                +-----------------------------+
```

---

## 3. Detailed Component Specifications

### 3.1 `bce.crypto`
* **Canonical JSON Serialization (`serialization.py`):**
  * `sort_keys=True`: Deterministic key ordering at every nesting depth.
  * `separators=(',', ':')`: Strips extraneous whitespace.
  * `ensure_ascii=False`: Native UTF-8 encoding preserving original Unicode code points without NFC normalization.
  * Strict integer boundary validation: $[-(2^{53}-1), 2^{53}-1]$.
  * Exact built-in type enforcement: strictly rejects floats, NaN, infinity, and custom subclasses of `int`, `str`, `list`, `dict`.
  * Cycle detection with stack-unwinding backtracking, permitting shared non-circular references (DAGs).
* **SHA-256 Hashing (`hashing.py`):**
  * `sha256_digest(data: bytes | str) -> bytes`: Returns raw 32-byte digest.
  * `sha256_hex(data: bytes | str) -> str`: Returns 64-character lowercase hex string.
  * `hash_json(data: Any) -> str`: Composes `canonical_json_bytes` and `sha256_hex`.
* **Merkle Trees (`merkle.py`):**
  * Leaf and parent node hashing: $H(\text{left} \parallel \text{right})$.
  * Odd-node handling: Duplicates last leaf at that level (Bitcoin standard, consensus/merkle.cpp). Note: Does NOT implement RFC 6962 (no power-of-two partitioning, no domain separation prefixes).
  * Duplicate-leaf ambiguity: Inherent Bitcoin-style ambiguity where `[A, B, C]` and `[A, B, C, C]` produce identical roots (CVE-2012-2459). Mitigated during full-block validation via unique transaction ID enforcement, though isolated SPV proofs remain ambiguous.
  * Inclusion proofs: Generates $O(\log N)$ sibling path and direction tuples.
  * Independent proof verification: Allows SPV light clients to verify transaction inclusion without downloading the whole block.
* **Digital Signatures (`signatures.py`):**
  * Standard ECDSA on the SECP256k1 elliptic curve using `cryptography` library.
  * Key generation: PKCS8 PEM private keys and 130-character uncompressed public key hex (`04...`).
  * Non-malleable DER signature encoding.

### 3.2 `bce.core`
* **Transaction (`transaction.py`):**
  * Encapsulates `sender`, `receiver`, `amount` (atomic units), `timestamp`, `nonce`, `signature`, `tx_id`.
  * `to_hashable_dict()`: Strictly excludes `signature` and `tx_id` from the preimage.
  * Invariant validation: positive amounts, safe bounds, valid signatures for non-system senders, system exemptions for `GENESIS` and `COINBASE`.
  * Scope & Limitation: Provides cryptographic sender authentication and replay protection (via nonces and cross-block duplicate prevention). Does not maintain a stateful balance ledger (UTXO pool or account state balance trie).
* **Block & BlockHeader (`block.py`):**
  * `BlockHeader`: Contains `index`, `previous_hash`, `timestamp`, `merkle_root`, `difficulty`, `nonce`.
  * Invariant: Header excludes `block_hash` from preimage, preventing circular references (ADR-002).
  * `Block`: Envelope containing `header`, `transactions`, and derived `block_hash`.
  * `create_genesis_block()`: Deterministic index 0 block with previous hash `"0"*64` and difficulty 0.
* **Proof of Work (`pow.py`):**
  * Iterative nonce incrementation until `header.compute_hash().startswith("0" * difficulty)`.
  * Fixed difficulty: Enforces configured difficulty; rejects negative difficulty in both miner and verifier.
  * Configurable iteration caps and execution performance profiling.
* **Blockchain Container (`blockchain.py`):**
  * Manages in-memory chain and pending transaction memory pool.
  * Tip tracking, coinbase reward attribution, block assembly, and block append validation under configured difficulty.

### 3.3 `bce.validation`
* **ChainValidator (`chain_validator.py`):**
  * Structured `ValidationResult(is_valid, error, fault_index)`.
  * Audits:
    1. Genesis block invariants (index 0, previous hash 64 zeroes, difficulty 0).
    2. Index continuity ($b_i.\text{index} == b_{i-1}.\text{index} + 1$).
    3. Cryptographic block linkage ($b_i.\text{previous\_hash} == b_{i-1}.\text{block\_hash}$).
    4. Header hash integrity ($b_i.\text{block\_hash} == b_i.\text{header}.\text{compute\_hash}()$).
    5. Merkle root integrity ($b_i.\text{header}.\text{merkle\_root} == b_i.\text{compute\_merkle\_root}()$).
    6. Monotonic timestamps ($b_i.\text{timestamp} \ge b_{i-1}.\text{timestamp}$).
    7. Semantic transaction validation and signature verification.
    8. Cross-block replay and duplicate transaction rejection.
    9. Fixed-difficulty consensus enforcement: ordinary blocks must match configured difficulty; negative difficulty and mid-chain difficulty changes are strictly rejected.
    10. Proof of work target verification.

### 3.4 `bce.storage`
* **BlockchainDatabase (`database.py`):**
  * Relational SQLite storage with foreign key constraints and indexed queries.
  * Tables: `blocks`, `transactions`, `pending_transactions`, `metadata`.
  * Atomic transactions: `save_chain()` persists metadata, all blocks, transactions, and pending pool within a single transaction boundary with full rollback on failure.
  * Independent post-load validation: Reconstructed chains are fully verified by `ChainValidator` under persisted difficulty before acceptance.

### 3.5 `bce.application`
* **Command-Line Interface (`cli.py`):**
  * Subcommands: `init`, `status`, `generate-keys`, `create-transaction`, `mine`, `list-blocks`, `show-block`, `validate`, `verify-transaction`, `export`, `import`.
  * Supports human-readable tables, raw `--json` machine outputs, and console binary entry point (`bce`).

### 3.6 `bce.network`
* **In-Memory Network Simulation (`node.py`):**
  * In-memory peer synchronization simulation using direct object references (no physical TCP/IP transport).
  * Peer registration and broadcast simulation.
  * Transaction and block propagation.
  * Nakamoto consensus: Greatest Cumulative Proof of Work rule ($\sum 16^D$), excluding genesis. Sibling chains are adopted only when cumulative work strictly exceeds local chain work; local chain is preserved on equal work.

---

## 4. Architectural Decision Records (ADRs)

* **ADR-001: Deterministic Canonical JSON Serialization**
  * *Context:* Hashing requires consistent byte serialization across machines.
  * *Decision:* RFC 8259-compliant canonical JSON (`sort_keys=True`, compact separators, no float tolerance).
* **ADR-002: Content vs. Identity Separation**
  * *Context:* A block's hash is the digest of its header; storing it inside the preimage causes circular hashing.
  * *Decision:* `BlockHeader` represents the hashable preimage; `block_hash` is derived and stored in `Block`.
* **ADR-003: ECDSA SECP256k1 for Digital Signatures**
  * *Context:* First-principles blockchain requires authenticated transactions.
  * *Decision:* Adopt standard SECP256k1 via `cryptography` rather than rolling custom signatures.
* **ADR-004: Independent Post-Load Verification**
  * *Context:* Data stored on disk or in SQLite may be tampered with outside the application.
  * *Decision:* Always execute `ChainValidator.validate()` after reconstructing the blockchain from SQLite.
* **ADR-005: Greatest Cumulative Work Nakamoto Consensus**
  * *Context:* Multiple nodes may develop forks in a distributed setting.
  * *Decision:* When synchronizing with peers, adopt the peer's chain only if it is fully valid under local consensus rules and has strictly greater cumulative Proof of Work ($\sum 16^D$, excluding genesis). If work is equal or lower, preserve local chain.
