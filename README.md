# Blockchain Core Engine (BCE)

A research-oriented Blockchain Core Engine implemented entirely from first principles using Python 3.12.

BCE is engineered specifically for academic evaluation, research experimentation, and faculty collaboration. It avoids external blockchain frameworks or pre-built platforms (such as Ethereum, Hyperledger, Web3.py, or Ganache), ensuring that every cryptographic data structure, validation invariant, and consensus mechanism is transparently authored and analyzed.

---

## Architecture Overview

BCE follows a clean **src-layout** with strict separation of concerns across functional modules:

```
src/
└── bce/
    ├── core/           # Domain models: Block, Transaction, and Blockchain container
    ├── crypto/         # Cryptographic primitives: SHA-256 and deterministic serialization
    ├── validation/     # Integrity verification: chain validation, tamper detection
    ├── storage/        # Persistence adapters: SQLite state storage
    └── application/    # Interfaces: CLI and research experiment runners

tests/                  # Automated unit, boundary, and negative test suites
research/               # Structured experiment specifications, benchmarks, and data
docs/                   # Architectural Decision Records (ADRs) and design documentation
```

---

## Technology Stack & Constraints

* **Language:** Python 3.12+
* **Cryptographic Primitives:** Python standard library `hashlib` (SHA-256)
* **Data Modeling:** Python standard library `dataclasses`
* **Serialization:** Deterministic canonical JSON serialization (standard library `json`)
* **Persistence:** Python standard library `sqlite3`
* **Testing:** Python standard library `unittest` (primary runner) and `pytest` (optional development runner)
* **Zero External Runtime Dependencies:** No third-party blockchain libraries permitted.

---

## Getting Started

### Prerequisites

* Python 3.12 or higher
* Git

### Installation

Clone the repository and set up a virtual environment (optional but recommended):

```bash
# Clone the repository
git clone <repository-url>
cd blockchain-core-engine

# Optional: Create and activate virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate

# Linux / macOS:
source .venv/bin/activate

# Optional: Install development dependencies (pytest)
pip install -r requirements.txt
```

---

## Running Tests

BCE ships with tests compatible with both Python's built-in `unittest` framework and `pytest`.

### 1. Using Built-in unittest (Zero Dependencies)

From the project root:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

### 2. Using pytest (If Installed)

```bash
pytest
```

---

## Research & Experimentation Workflow

BCE is designed for reproducible experimental research. Every experiment documented in `research/` follows the template defined in `docs/research_notes.md`:

1. **Objective & Hypothesis:** Formal statement of the mechanism under test.
2. **Methodology:** Deterministic conditions, fixtures, and control parameters.
3. **Observations & Evidence:** Quantifiable outcomes without fabricated claims.
4. **Reproducibility:** Explicit configuration commands and environment stamps.

---

## Project Status

* **Phase:** Phase 1 – Project Architecture and Engineering Foundation
* **Current Sub-task:** Sub-task 1.1 – Project Scaffolding & Environment Setup
