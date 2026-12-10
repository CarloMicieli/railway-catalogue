from __future__ import annotations

import unittest
import uuid

from railway_cli.identifiers import (
    manufacturer_id,
    railway_company_id,
    railway_model_id,
    rolling_stock_id,
    slugify,
    validate_product_code,
)


class IdentifierTests(unittest.TestCase):
    def test_slugify_normalizes_repository_style_slugs(self) -> None:
        self.assertEqual(slugify("ÖBB / CFF-FFS"), "obb-cff-ffs")
        self.assertEqual(slugify("BigModels"), "bigmodels")

    def test_slugify_rejects_empty_result(self) -> None:
        with self.assertRaises(ValueError):
            slugify("---")

    def test_product_code_is_preserved_when_safe_for_a_filename(self) -> None:
        self.assertEqual(validate_product_code(" 60447-B "), "60447-B")
        self.assertEqual(validate_product_code("0470.10-(1)"), "0470.10-(1)")
        for value in ("", ".", "..", "a/b", r"a\b", "A C", "a:b"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_product_code(value)

    def test_reference_and_model_ids_follow_catalogue_conventions(self) -> None:
        self.assertEqual(manufacturer_id("bigmodels"), "trn:manufacturer:bigmodels")
        self.assertEqual(railway_company_id("fs"), "trn:railway-company:fs")
        self.assertEqual(
            railway_model_id("bigmodels", "85000"),
            "trn:railway-model:bigmodels:85000",
        )

    def test_rolling_stock_id_contains_uuid(self) -> None:
        identifier = rolling_stock_id()
        self.assertTrue(identifier.startswith("trn:rolling-stock:"))
        uuid.UUID(identifier.removeprefix("trn:rolling-stock:"))


if __name__ == "__main__":
    unittest.main()
