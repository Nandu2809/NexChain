"""Unit tests for the BCE command-line interface (CLI)."""

import json
import os
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from bce.application.cli import main
from bce.crypto.signatures import generate_key_pair


class TestCLI(unittest.TestCase):
    """Verifies all CLI subcommands against an isolated SQLite test database."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_cli.sqlite3")
        self.priv_alice, self.pub_alice = generate_key_pair()
        self.priv_bob, self.pub_bob = generate_key_pair()
        self.priv_miner, self.pub_miner = generate_key_pair()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_cli_init_and_status(self) -> None:
        """Testing init and status subcommands."""
        # Init
        exit_code = main(["--db", self.db_path, "init", "--difficulty", "1"])
        self.assertEqual(exit_code, 0)
        self.assertTrue(os.path.exists(self.db_path))

        # Status text
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["--db", self.db_path, "status"])
            self.assertEqual(code, 0)
            self.assertIn("BCE Blockchain Status", fake_out.getvalue())
            self.assertIn("Blocks count:        1", fake_out.getvalue())

        # Status JSON
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["--db", self.db_path, "--json", "status"])
            self.assertEqual(code, 0)
            data = json.loads(fake_out.getvalue())
            self.assertEqual(data["blocks_count"], 1)
            self.assertTrue(data["is_valid"])

    def test_cli_generate_keys(self) -> None:
        """Testing generate-keys command."""
        key_file = str(Path(self.temp_dir.name) / "alice_priv.pem")
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["generate-keys", "--out", key_file])
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(key_file))
            self.assertIn("Public Key (Hex):", fake_out.getvalue())

    def test_cli_end_to_end_flow(self) -> None:
        """Testing create-transaction -> mine -> list-blocks -> show-block -> validate -> verify-tx."""
        main(["--db", self.db_path, "init", "--difficulty", "1"])

        # Write alice private key to file
        alice_key_path = str(Path(self.temp_dir.name) / "alice.pem")
        Path(alice_key_path).write_text(self.priv_alice, encoding="utf-8")

        # Create Transaction
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main([
                "--db", self.db_path,
                "create-transaction",
                "--sender", self.pub_alice,
                "--receiver", self.pub_bob,
                "--amount", "40",
                "--nonce", "1",
                "--private-key", alice_key_path,
            ])
            self.assertEqual(code, 0)
            self.assertIn("Transaction created", fake_out.getvalue())

        # Mine block
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main([
                "--db", self.db_path,
                "mine",
                "--miner", self.pub_miner,
            ])
            self.assertEqual(code, 0)
            self.assertIn("Block mined successfully", fake_out.getvalue())

        # Validate
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["--db", self.db_path, "validate"])
            self.assertEqual(code, 0)
            self.assertIn("Blockchain is VALID", fake_out.getvalue())

        # List blocks JSON
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["--db", self.db_path, "--json", "list-blocks"])
            self.assertEqual(code, 0)
            blocks_data = json.loads(fake_out.getvalue())
            self.assertEqual(len(blocks_data), 2)
            user_tx = blocks_data[1]["transactions"][1]
            user_tx_id = user_tx["tx_id"]

        # Verify transaction inclusion proof
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main([
                "--db", self.db_path,
                "verify-transaction",
                "--tx-id", user_tx_id,
            ])
            self.assertEqual(code, 0)
            self.assertIn("Proof Valid:  YES", fake_out.getvalue())

        # Export and Import
        export_file = str(Path(self.temp_dir.name) / "exported.json")
        code = main(["--db", self.db_path, "export", "--out", export_file])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(export_file))

        import_db = str(Path(self.temp_dir.name) / "imported.sqlite3")
        code = main(["--db", import_db, "import", "--file", export_file])
        self.assertEqual(code, 0)

        # Validate imported
        with patch("sys.stdout", new=StringIO()) as fake_out:
            code = main(["--db", import_db, "validate"])
            self.assertEqual(code, 0)
            self.assertIn("Blockchain is VALID", fake_out.getvalue())

    def test_cli_invocation_methods_and_no_warning(self) -> None:
        """Verifies invocation via python -m bce.application.cli and console script bce with zero warnings."""
        import shutil
        import subprocess
        import sys

        # 1. Module invocation
        res_mod = subprocess.run(
            [sys.executable, "-m", "bce.application.cli", "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_mod.returncode, 0)
        self.assertEqual(res_mod.stderr.strip(), "")
        self.assertIn("usage: bce", res_mod.stdout)

        # 2. Console script entry point
        bce_path = shutil.which("bce")
        self.assertIsNotNone(bce_path, "Console script 'bce' must be installed on PATH.")
        res_bin = subprocess.run([bce_path, "--help"], capture_output=True, text=True)
        self.assertEqual(res_bin.returncode, 0)
        self.assertEqual(res_bin.stderr.strip(), "")
        self.assertIn("usage: bce", res_bin.stdout)

    def test_cli_init_negative_difficulty_rejected(self) -> None:
        """CLI init command must reject negative difficulty and exit non-zero."""
        with patch("sys.stderr", new=StringIO()) as fake_err:
            code = main(["--db", self.db_path, "init", "--difficulty", "-1"])
            self.assertEqual(code, 1)
            self.assertIn("non-negative", fake_err.getvalue().lower())
        self.assertFalse(os.path.exists(self.db_path))

    def test_cli_import_invalid_difficulty_chain_rejected(self) -> None:
        """CLI import must reject exported JSON whose block violates configured difficulty."""
        main(["--db", self.db_path, "init", "--difficulty", "1"])
        with patch("sys.stdout", new=StringIO()):
            main(["--db", self.db_path, "mine", "--miner", self.pub_miner])

        export_file = Path(self.temp_dir.name) / "bad_export.json"
        main(["--db", self.db_path, "export", "--out", str(export_file)])

        payload = json.loads(export_file.read_text(encoding="utf-8"))
        # Tamper block 1 difficulty to 0 while top-level consensus difficulty stays 1
        payload["chain"][1]["header"]["difficulty"] = 0
        export_file.write_text(json.dumps(payload), encoding="utf-8")

        import_db = str(Path(self.temp_dir.name) / "rejected_import.sqlite3")
        with patch("sys.stderr", new=StringIO()) as fake_err:
            code = main(["--db", import_db, "import", "--file", str(export_file)])
            self.assertEqual(code, 1)
            self.assertIn("import failed", fake_err.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
