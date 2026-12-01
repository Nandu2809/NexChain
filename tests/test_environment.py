"""Environment and package structure verification tests."""

import importlib
import sys
import unittest


class TestEnvironmentVerification(unittest.TestCase):
    """Verifies runtime environment, Python version, and standard library readiness."""

    def test_python_version_is_at_least_3_12(self) -> None:
        """Verify the Python interpreter meets the minimum requirement (Python 3.12+)."""
        self.assertGreaterEqual(
            sys.version_info[:2],
            (3, 12),
            f"Python 3.12+ is required. Current version: {sys.version}",
        )

    def test_standard_library_dependencies_available(self) -> None:
        """Verify all required standard library modules can be imported without issues."""
        required_modules = ["hashlib", "dataclasses", "json", "sqlite3", "typing"]
        for module_name in required_modules:
            with self.subTest(module=module_name):
                mod = importlib.import_module(module_name)
                self.assertIsNotNone(mod, f"Failed to import required module: {module_name}")

    def test_sha256_algorithm_available_in_hashlib(self) -> None:
        """Verify that SHA-256 hash algorithm is available in hashlib."""
        import hashlib

        hasher = hashlib.sha256(b"bce_environment_verification")
        digest = hasher.hexdigest()
        self.assertEqual(len(digest), 64, "SHA-256 digest must be exactly 64 hex characters.")

    def test_bce_package_importability(self) -> None:
        """Verify that the root bce package can be imported and exports version metadata."""
        import bce

        self.assertTrue(hasattr(bce, "__version__"), "bce root package must define __version__.")
        self.assertEqual(bce.__version__, "0.1.0")

    def test_bce_subpackage_importability(self) -> None:
        """Verify that all core architectural subpackages are importable."""
        subpackages = [
            "bce.core",
            "bce.crypto",
            "bce.validation",
            "bce.storage",
            "bce.application",
            "bce.network",
        ]
        for subpkg in subpackages:
            with self.subTest(subpackage=subpkg):
                mod = importlib.import_module(subpkg)
                self.assertIsNotNone(mod, f"Subpackage {subpkg} could not be imported.")

        from bce.storage import BlockchainDatabase, StorageError
        self.assertIsNotNone(BlockchainDatabase)
        self.assertIsNotNone(StorageError)


if __name__ == "__main__":
    unittest.main()
