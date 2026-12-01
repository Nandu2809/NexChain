"""Command-line interface (CLI) for the Blockchain Core Engine (BCE)."""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

from bce.core.blockchain import Blockchain
from bce.core.transaction import Transaction
from bce.crypto.merkle import generate_merkle_proof, verify_merkle_proof
from bce.crypto.signatures import generate_key_pair
from bce.storage.database import BlockchainDatabase, StorageError
from bce.validation.chain_validator import ChainValidator

DEFAULT_DB_PATH = "bce_data.sqlite3"


def get_db(db_path: str) -> BlockchainDatabase:
    """Helper to instantiate BlockchainDatabase."""
    return BlockchainDatabase(db_path)


def load_or_init_chain(db: BlockchainDatabase, default_difficulty: int = 1) -> Blockchain:
    """Loads existing chain from DB or initializes a fresh genesis chain if empty."""
    try:
        return db.load_chain(verify_integrity=False)
    except StorageError:
        bc = Blockchain(difficulty=default_difficulty)
        db.save_chain(bc)
        return bc


def cmd_init(args: argparse.Namespace) -> int:
    """Initializes a new blockchain database."""
    if args.difficulty < 0:
        print(f"Error: Consensus difficulty must be non-negative, got {args.difficulty}.", file=sys.stderr)
        return 1

    db_path = args.db
    if os.path.exists(db_path) and not args.force:
        print(f"Error: Database '{db_path}' already exists. Use --force to overwrite.", file=sys.stderr)
        return 1

    if os.path.exists(db_path) and args.force:
        os.remove(db_path)

    db = get_db(db_path)
    try:
        bc = Blockchain(difficulty=args.difficulty)
        db.save_chain(bc)
        print(f"Initialized new BCE blockchain at '{db_path}' with difficulty {args.difficulty}.")
        print(f"Genesis Block Hash: {bc.latest_block.block_hash}")
        return 0
    except Exception as err:
        print(f"Initialization failed: {err}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_status(args: argparse.Namespace) -> int:
    """Displays current blockchain summary and health metrics."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    tip = bc.latest_block
    res = bc.validate()
    db.close()

    status_data = {
        "blocks_count": len(bc.chain),
        "difficulty": bc.difficulty,
        "tip_index": tip.header.index,
        "tip_hash": tip.block_hash,
        "tip_timestamp": tip.header.timestamp,
        "is_valid": res.is_valid,
        "validation_error": res.error,
        "pending_transactions_count": len(bc.pending_transactions),
    }

    if args.json:
        print(json.dumps(status_data, indent=2))
    else:
        print("=== BCE Blockchain Status ===")
        print(f"  Blocks count:        {status_data['blocks_count']}")
        print(f"  Difficulty:          {status_data['difficulty']}")
        print(f"  Tip Block Index:     {status_data['tip_index']}")
        print(f"  Tip Block Hash:      {status_data['tip_hash']}")
        print(f"  Chain Valid:         {'YES' if status_data['is_valid'] else 'NO (FAULT)'}")
        if not status_data["is_valid"]:
            print(f"  Fault:               {status_data['validation_error']}")
        print(f"  Pending tx count:    {status_data['pending_transactions_count']}")
    return 0


def cmd_generate_keys(args: argparse.Namespace) -> int:
    """Generates an ECDSA SECP256k1 keypair."""
    priv_pem, pub_hex = generate_key_pair()

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(priv_pem, encoding="utf-8")
        print(f"Private key written to: {out_path}")

    print("=== Generated ECDSA SECP256k1 Keypair ===")
    print(f"Public Key (Hex): {pub_hex}")
    if not args.out:
        print("\nPrivate Key (PEM):")
        print(priv_pem.strip())
    return 0


def cmd_create_transaction(args: argparse.Namespace) -> int:
    """Creates, signs, and records a transaction."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)

    # Read private key if provided
    priv_pem = args.private_key
    if priv_pem and os.path.exists(priv_pem):
        priv_pem = Path(priv_pem).read_text(encoding="utf-8")

    ts = int(time.time())
    tx = Transaction(
        sender=args.sender,
        receiver=args.receiver,
        amount=args.amount,
        timestamp=ts,
        nonce=args.nonce,
    )

    if priv_pem:
        tx.sign(priv_pem)

    try:
        tx.validate()
        bc.add_transaction(tx)
        # Note: In a persistent app, pending transactions are kept in memory or pending pool table.
        # Save updated chain state to DB
        db.save_chain(bc)
        db.close()
        print(f"Transaction created and added to pending pool: {tx.tx_id}")
        if args.json:
            print(json.dumps(tx.to_dict(), indent=2))
        return 0
    except Exception as err:
        db.close()
        print(f"Transaction creation failed: {err}", file=sys.stderr)
        return 1


def cmd_mine(args: argparse.Namespace) -> int:
    """Mines pending transactions into a new block."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)

    print(f"Mining block {bc.latest_block.header.index + 1} at difficulty {bc.difficulty}...")
    try:
        block, hashes, elapsed = bc.mine_pending_transactions(
            miner_address=args.miner,
            max_iterations=args.max_iterations,
        )
        db.save_block(block)
        db.close()

        hashrate = hashes / elapsed if elapsed > 0 else 0
        print(f"Block mined successfully!")
        print(f"  Index:       {block.header.index}")
        print(f"  Hash:        {block.block_hash}")
        print(f"  Nonce:       {block.header.nonce}")
        print(f"  Txs:         {len(block.transactions)}")
        print(f"  Hashes:      {hashes}")
        print(f"  Time:        {elapsed:.4f}s ({hashrate:.2f} H/s)")
        return 0
    except Exception as err:
        db.close()
        print(f"Mining failed: {err}", file=sys.stderr)
        return 1


def cmd_list_blocks(args: argparse.Namespace) -> int:
    """Lists summary of all blocks in the chain."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    db.close()

    if args.json:
        blocks_data = [b.to_dict() for b in bc.chain]
        print(json.dumps(blocks_data, indent=2))
        return 0

    print("=== Blockchain Blocks ===")
    print(f"{'Index':<6} {'Hash':<64} {'Txs':<5} {'Nonce':<8} {'Timestamp':<12}")
    print("-" * 100)
    for b in bc.chain:
        print(
            f"{b.header.index:<6} {b.block_hash:<64} {len(b.transactions):<5} "
            f"{b.header.nonce:<8} {b.header.timestamp:<12}"
        )
    return 0


def cmd_show_block(args: argparse.Namespace) -> int:
    """Displays full details of a block."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    db.close()

    block: Optional[Blockchain] = None
    if args.index is not None:
        block = bc.get_block_by_index(args.index)
    elif args.hash:
        block = bc.get_block_by_hash(args.hash)
    else:
        block = bc.latest_block

    if not block:
        print("Block not found.", file=sys.stderr)
        return 1

    print(json.dumps(block.to_dict(), indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Validates the blockchain integrity."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    db.close()

    result = bc.validate()
    if result.is_valid:
        print("Blockchain is VALID. All cryptographic hashes, linkages, and invariants hold.")
        return 0
    else:
        print(f"Blockchain is INVALID!", file=sys.stderr)
        print(f"  Fault Index: {result.fault_index}", file=sys.stderr)
        print(f"  Error:       {result.error}", file=sys.stderr)
        return 1


def cmd_verify_transaction(args: argparse.Namespace) -> int:
    """Verifies Merkle inclusion proof for a given transaction."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    db.close()

    tx_info = bc.get_transaction(args.tx_id)
    if not tx_info:
        print(f"Transaction '{args.tx_id}' not found in any confirmed block.", file=sys.stderr)
        return 1

    tx, block_idx = tx_info
    block = bc.get_block_by_index(block_idx)
    tx_ids = [t.tx_id for t in block.transactions]
    tx_index = tx_ids.index(args.tx_id)

    proof = generate_merkle_proof(tx_ids, tx_index)
    is_valid = verify_merkle_proof(args.tx_id, proof, block.header.merkle_root)

    print(f"=== Transaction Merkle Inclusion Proof ===")
    print(f"  Tx ID:        {args.tx_id}")
    print(f"  Block Index:  {block_idx}")
    print(f"  Merkle Root:  {block.header.merkle_root}")
    print(f"  Proof Steps:  {len(proof)}")
    print(f"  Proof Valid:  {'YES' if is_valid else 'NO'}")
    return 0 if is_valid else 1


def cmd_export(args: argparse.Namespace) -> int:
    """Exports blockchain data to a JSON file."""
    db = get_db(args.db)
    bc = load_or_init_chain(db)
    db.close()

    out_path = Path(args.out)
    out_path.write_text(json.dumps(bc.to_dict(), indent=2), encoding="utf-8")
    print(f"Exported {len(bc.chain)} blocks to '{out_path}'.")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    """Imports blockchain data from a JSON file."""
    in_path = Path(args.file)
    if not in_path.exists():
        print(f"Error: Import file '{in_path}' does not exist.", file=sys.stderr)
        return 1

    try:
        raw_data = json.loads(in_path.read_text(encoding="utf-8"))
        imported_bc = Blockchain.from_dict(raw_data)
    except Exception as err:
        print(f"Import failed: {err}", file=sys.stderr)
        return 1

    db = get_db(args.db)
    try:
        db.save_chain(imported_bc)
        print(f"Successfully imported {len(imported_bc.chain)} blocks into '{args.db}'.")
        return 0
    except Exception as err:
        print(f"Import failed during persistence: {err}", file=sys.stderr)
        return 1
    finally:
        db.close()


def build_parser() -> argparse.ArgumentParser:
    """Builds the top-level command-line parser."""
    parser = argparse.ArgumentParser(
        prog="bce",
        description="Blockchain Core Engine (BCE) CLI - Research and Educational Tool",
    )
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help=f"Database file path (default: {DEFAULT_DB_PATH})")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")

    subparsers = parser.add_subparsers(dest="subcommand", help="Available commands")

    # init
    p_init = subparsers.add_parser("init", help="Initialize a new blockchain database")
    p_init.add_argument("--difficulty", type=int, default=1, help="Consensus difficulty (default: 1)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing database")
    p_init.set_defaults(func=cmd_init)

    # status
    p_status = subparsers.add_parser("status", help="Show current blockchain status")
    p_status.set_defaults(func=cmd_status)

    # generate-keys
    p_keys = subparsers.add_parser("generate-keys", help="Generate an ECDSA SECP256k1 keypair")
    p_keys.add_argument("--out", help="Output file path for private key PEM")
    p_keys.set_defaults(func=cmd_generate_keys)

    # create-transaction
    p_tx = subparsers.add_parser("create-transaction", help="Create and record a transaction")
    p_tx.add_argument("--sender", required=True, help="Sender public key hex")
    p_tx.add_argument("--receiver", required=True, help="Receiver public key hex")
    p_tx.add_argument("--amount", type=int, required=True, help="Atomic integer amount")
    p_tx.add_argument("--nonce", type=int, default=1, help="Transaction sequence nonce")
    p_tx.add_argument("--private-key", help="Sender's private key PEM (or path to PEM file)")
    p_tx.set_defaults(func=cmd_create_transaction)

    # mine
    p_mine = subparsers.add_parser("mine", help="Mine pending transactions into a new block")
    p_mine.add_argument("--miner", required=True, help="Miner address for coinbase reward")
    p_mine.add_argument("--max-iterations", type=int, default=20_000_000, help="Maximum nonce search iterations")
    p_mine.set_defaults(func=cmd_mine)

    # list-blocks
    p_lb = subparsers.add_parser("list-blocks", help="List summary of blocks in chain")
    p_lb.set_defaults(func=cmd_list_blocks)

    # show-block
    p_sb = subparsers.add_parser("show-block", help="Show full block details")
    p_sb.add_argument("--index", type=int, help="Block sequence index")
    p_sb.add_argument("--hash", help="Block 64-char hex hash")
    p_sb.set_defaults(func=cmd_show_block)

    # validate
    p_val = subparsers.add_parser("validate", help="Validate complete blockchain integrity")
    p_val.set_defaults(func=cmd_validate)

    # verify-transaction
    p_vt = subparsers.add_parser("verify-transaction", help="Verify Merkle inclusion proof for a transaction")
    p_vt.add_argument("--tx-id", required=True, help="64-character hexadecimal transaction ID")
    p_vt.set_defaults(func=cmd_verify_transaction)

    # export
    p_exp = subparsers.add_parser("export", help="Export blockchain to JSON file")
    p_exp.add_argument("--out", required=True, help="Output JSON file path")
    p_exp.set_defaults(func=cmd_export)

    # import
    p_imp = subparsers.add_parser("import", help="Import blockchain from JSON file")
    p_imp.add_argument("--file", required=True, help="Input JSON file path")
    p_imp.set_defaults(func=cmd_import)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Main CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        return 0

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
