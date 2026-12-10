from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from railway_cli.repository import (
    CatalogueRepository,
    DuplicateFileError,
    Reference,
    RepositoryError,
)

ROOT = Path(__file__).resolve().parents[1]


class CatalogueRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "schemas").mkdir()
        (self.root / "models" / "bigmodels").mkdir(parents=True)
        shutil.copy2(
            ROOT / "schemas" / "catalogue-model-v1.schema.json",
            self.root / "schemas" / "catalogue-model-v1.schema.json",
        )
        self.existing = {
            "manufacturer": {
                "id": "trn:manufacturer:bigmodels",
                "name": "BigModels",
            },
            "railwayCompanies": [
                {
                    "id": "trn:railway-company:fs",
                    "name": "Ferrovie dello Stato Italiane",
                }
            ],
            "railwayModel": {
                "id": "trn:railway-model:bigmodels:85000",
                "manufacturerId": "trn:manufacturer:bigmodels",
                "productCode": "85000",
                "description": {"it": "Esistente"},
                "scale": "H0",
                "epoch": "IVb",
                "category": "LOCOMOTIVES",
                "powerMethod": "DC",
                "rollingStocks": [],
            },
        }
        (self.root / "models" / "bigmodels" / "85000.json").write_text(
            json.dumps(self.existing), encoding="utf-8"
        )
        self.repository = CatalogueRepository(self.root)

    def test_references_are_derived_from_existing_documents(self) -> None:
        manufacturers, companies = self.repository.references()
        self.assertEqual(
            manufacturers["bigmodels"],
            Reference("trn:manufacturer:bigmodels", "BigModels"),
        )
        self.assertEqual(companies["fs"].name, "Ferrovie dello Stato Italiane")
        self.assertEqual(
            self.repository.find_manufacturer("BigModels", manufacturers),
            manufacturers["bigmodels"],
        )
        self.assertEqual(
            self.repository.find_manufacturer(
                "trn:manufacturer:bigmodels", manufacturers
            ),
            manufacturers["bigmodels"],
        )

    def test_conflicting_existing_reference_names_are_reported(self) -> None:
        conflicting = dict(self.existing)
        conflicting["manufacturer"] = {
            "id": "trn:manufacturer:bigmodels",
            "name": "Different name",
        }
        path = self.root / "models" / "other" / "1.json"
        path.parent.mkdir()
        path.write_text(json.dumps(conflicting), encoding="utf-8")

        with self.assertRaisesRegex(RepositoryError, "conflicting reference"):
            self.repository.references()

    def test_unique_reference_reuses_only_an_equivalent_name(self) -> None:
        manufacturers, _ = self.repository.references()
        reused = self.repository.ensure_unique_reference(
            "bigmodels",
            "BigModels",
            manufacturers,
            company=False,
        )
        self.assertEqual(reused, manufacturers["bigmodels"])
        with self.assertRaises(RepositoryError):
            self.repository.ensure_unique_reference(
                "bigmodels",
                "Big Models",
                manufacturers,
                company=False,
            )
        with self.assertRaisesRegex(RepositoryError, "already exists"):
            self.repository.ensure_unique_reference(
                "big-models",
                "BigModels",
                manufacturers,
                company=False,
            )

    def test_model_and_stock_ids_are_collected_for_duplicate_checks(self) -> None:
        document = {
            **self.existing,
            "railwayModel": {
                **self.existing["railwayModel"],
                "rollingStocks": [
                    {
                        "id": "trn:rolling-stock:existing",
                        "railwayCompanyId": "trn:railway-company:fs",
                        "seriesCode": "E.646",
                    }
                ],
            },
        }
        (self.root / "models" / "bigmodels" / "85000.json").write_text(
            json.dumps(document), encoding="utf-8"
        )
        self.assertEqual(
            self.repository.model_and_stock_ids(),
            {
                "trn:railway-model:bigmodels:85000",
                "trn:rolling-stock:existing",
            },
        )

    def test_save_writes_canonical_utf8_json_without_overwrite(self) -> None:
        document = {
            **self.existing,
            "railwayModel": {
                **self.existing["railwayModel"],
                "id": "trn:railway-model:bigmodels:85001",
                "productCode": "85001",
                "description": {"it": "Locomotiva à prova"},
            },
        }
        path = self.repository.save_document(document, "bigmodels", "85001")
        self.assertEqual(path, self.root / "models" / "bigmodels" / "85001.json")
        contents = path.read_text(encoding="utf-8")
        self.assertIn("à", contents)
        self.assertTrue(contents.endswith("\n"))
        self.assertEqual(
            contents,
            json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        )

        with self.assertRaises(DuplicateFileError):
            self.repository.save_document(document, "bigmodels", "85001")

    def test_target_path_rejects_path_components(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.target_path("bigmodels", "../85001")


if __name__ == "__main__":
    unittest.main()
