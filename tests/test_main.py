from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from railway_cli.main import run_create
from railway_cli.repository import CatalogueRepository, Reference

ROOT = Path(__file__).resolve().parents[1]


class CreateCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "schemas").mkdir()
        (self.root / "models" / "example").mkdir(parents=True)
        shutil.copy2(
            ROOT / "schemas" / "catalogue-model-v1.schema.json",
            self.root / "schemas" / "catalogue-model-v1.schema.json",
        )
        self.repository = CatalogueRepository(self.root)

    def test_run_create_builds_validates_reviews_and_saves(self) -> None:
        selected = Reference("trn:manufacturer:example", "Example")
        values = {
            "productCode": "ABC-1",
            "description": {"it": "Modello di prova"},
            "scale": "H0",
            "epoch": "IVb",
            "category": "LOCOMOTIVES",
            "powerMethod": "DC",
        }
        stocks = [
            {
                "id": "trn:rolling-stock:1234",
                "railwayCompanyId": "trn:railway-company:fs",
                "seriesCode": "E.646",
                "locomotiveType": "ELECTRIC_LOCOMOTIVE",
            }
        ]
        companies = [Reference("trn:railway-company:fs", "FS")]
        with (
            mock.patch("railway_cli.main.manufacturer", return_value=selected) as choose,
            mock.patch("railway_cli.main.model_values", return_value=values),
            mock.patch(
                "railway_cli.main.rolling_stocks",
                return_value=(stocks, companies),
            ),
            mock.patch("railway_cli.main.review_action", return_value="save") as review,
            mock.patch("railway_cli.main.questionary.print"),
        ):
            saved = run_create(self.repository, "example")

        choose.assert_called_once()
        self.assertEqual(choose.call_args.args[-1], "example")
        review.assert_called_once()
        preview = review.call_args.args[0]
        self.assertIn('"trn:railway-model:example:ABC-1"', preview)
        self.assertEqual(
            saved,
            self.root / "models" / "example" / "ABC-1.json",
        )
        document = json.loads(saved.read_text(encoding="utf-8"))
        self.assertEqual(document["railwayModel"]["rollingStocks"], stocks)


if __name__ == "__main__":
    unittest.main()
