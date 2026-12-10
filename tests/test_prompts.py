from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from railway_cli import prompts
from railway_cli.schema import CatalogueSchema

ROOT = Path(__file__).resolve().parents[1]


class PromptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = CatalogueSchema.load(
            ROOT / "schemas" / "catalogue-model-v1.schema.json"
        )

    def test_optional_enum_skip_returns_none(self) -> None:
        with mock.patch("railway_cli.prompts.select", return_value=prompts.SKIP):
            self.assertIsNone(
                prompts.select_enum(
                    self.schema,
                    "Availability:",
                    ("railwayModel", "availabilityStatus"),
                    optional=True,
                )
            )

    def test_optional_numeric_validation_rejects_non_finite_values(self) -> None:
        path = (
            "railwayModel",
            "rollingStocks",
            "items",
            "technicalMinimumRadiusMm",
        )
        self.assertEqual(
            prompts._validate_number(self.schema, "nan", path),
            "Enter a finite number.",
        )
        self.assertTrue(prompts._validate_number(self.schema, "360", path))


if __name__ == "__main__":
    unittest.main()
