# Blockchain Core Engine (BCE) - Architecture Specification

## 1. System Philosophy and Objectives

The Blockchain Core Engine (BCE) is a research-grade blockchain implementation developed from first principles in Python 3.12. The system aims to provide:

1. **Absolute Transparency:** No opaque framework magic; all cryptographic primitives, data structures, and state transitions are explicitly authored.
2. **Deterministic State Computation:** Cryptographic hashing and block validation require byte-level deterministic serialization.
3. **Decoupled Architecture:** Strict separation between domain state, cryptographic hashing, persistence, and external interfaces.
4. **Research Reproducibility:** Standardized hooks for experimental validation, tamper injection, and performance benchmarking.

---

## 2. Module Boundaries & Responsibilities

```
                      +-----------------------------+
                      |       bce.application       |
                      |     (CLI & Harnesses)       |
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+
                      |          bce.core           |
                      | (Block, Tx, Blockchain)    |
                      +-------+--------------+------+
                              |              |
              +---------------+              +---------------+
              v                                              v
+---------------------------+                  +---------------------------+
|        bce.crypto         |                  |      bce.validation       |
| (Canonical Serializer,    |                  | (Chain Invariants,        |
|  SHA-256 Hashing)         |                  |  Tamper Detection)        |
+---------------------------+                  +---------------------------+
              |                                              |
              +---------------+              +---------------+
                              |              |
                              v              v
                      +-----------------------------+
                      |         bce.storage         |
                      |      (SQLite Persistence)   |
                      +-----------------------------+
```

### 2.1 `bce.crypto`
* **Responsibilities:**
  * Deterministic serialization of transaction and block structures.
  * Canonical encoding (strict UTF-8, alphabetically sorted dictionary keys, no extraneous whitespace).
  * Cryptographic SHA-256 hash computation over canonical byte representations.
* **Invariants:**
  * Must never produce divergent byte representations for identical semantic states.
  * Pure functions only; no external I/O or state modification.

### 2.2 `bce.core`
* **Responsibilities:**
  * Domain data structures: `Transaction`, `BlockHeader`, `Block`.
  * In-memory chain container: `Blockchain`.
  * Genesis block definition and sequential block linking.
* **Invariants:**
  * Data entities utilize `dataclasses` with explicit type annotations.
  * Clear separation between an entity's content payload and its computed hash digest.

### 2.3 `bce.validation`
* **Responsibilities:**
  * Invariant verification for individual blocks and entire chains.
  * Validation checks:
    1. Genesis block integrity.
    2. Index continuity (`block[i].index == block[i-1].index + 1`).
    3. Hash linkage integrity (`block[i].previous_hash == block[i-1].hash`).
    4. Payload integrity (`block[i].hash == compute_hash(block[i])`).
    5. Timestamp monotonicity.
* **Invariants:**
  * Validation functions return structured validation results (status boolean, failure reason, fault index) rather than silently failing.

### 2.4 `bce.storage`
* **Responsibilities:**
  * SQLite persistence adapter.
  * Serialization and deserialization between database records and domain entities.
* **Invariants:**
  * Domain logic in `bce.core` must remain independent of database schema details.

### 2.5 `bce.application`
* **Responsibilities:**
  * Command-line interfaces, experiment runners, and demonstration harnesses.

---

## 3. Architectural Decision Records (ADRs)

### ADR-001: Deterministic Canonical JSON Serialization
* **Status:** Accepted
* **Context:** In blockchain systems, hashing an object requires consistent byte serialization. Default JSON serialization or object stringification can yield differing outputs across runs, platforms, or Python versions (due to key ordering differences or whitespace variations), which breaks hash validity.
* **Decision:** Implement a canonical serialization contract using `json.dumps(..., sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')`.
* **Consequences:** Eliminates hash malleability caused by serialization non-determinism.

### ADR-002: Separation of Content and Hash Identity
* **Status:** Accepted
* **Context:** A block's hash is the cryptographic digest of its contents. Storing the hash inside the serialized payload while computing that same hash introduces circular references.
* **Decision:** Block headers encapsulate the hashable fields (`index`, `timestamp`, `previous_hash`, `merkle_root`/`transactions_hash`, `nonce`). The block hash is derived from this canonical header digest.
* **Consequences:** Prevents field tampering and circular hashing bugs.

### ADR-003: Zero Third-Party Runtime Dependencies
* **Status:** Accepted
* **Context:** Research and academic evaluation require verifiable, standalone code without external framework black boxes.
* **Decision:** Restrict core runtime dependencies to the Python 3.12 standard library.
* **Consequences:** Maximizes portability, auditability, and long-term research reproducibility.
