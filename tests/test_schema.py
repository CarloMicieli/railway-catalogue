from __future__ import annotations

import unittest
from pathlib import Path

from railway_cli.schema import CatalogueSchema

ROOT = Path(__file__).resolve().parents[1]


class CatalogueSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = CatalogueSchema.load(
            ROOT / "schemas" / "catalogue-model-v1.schema.json"
        )

    def test_enums_are_read_through_root_schema_references(self) -> None:
        self.assertIn("LOCOMOTIVES", self.schema.enum("railwayModel", "category"))
        self.assertIn(
            "ELECTRIC_LOCOMOTIVE",
            self.schema.enum(
                "railwayModel", "rollingStocks", "items", "locomotiveType"
            ),
        )
        self.assertIn(
            "NOT_APPLICABLE",
            self.schema.enum(
                "railwayModel",
                "rollingStocks",
                "items",
                "technicalLights",
            ),
        )

    def test_schema_validates_complete_documents(self) -> None:
        document = {
            "manufacturer": {
                "id": "trn:manufacturer:example",
                "name": "Example",
            },
            "railwayCompanies": [
                {
                    "id": "trn:railway-company:fs",
                    "name": "Ferrovie dello Stato Italiane",
                }
            ],
            "railwayModel": {
                "id": "trn:railway-model:example:ABC-1",
                "manufacturerId": "trn:manufacturer:example",
                "productCode": "ABC-1",
                "description": {"it": "Modello di prova"},
                "scale": "H0",
                "epoch": "IVb",
                "category": "LOCOMOTIVES",
                "powerMethod": "DC",
                "rollingStocks": [
                    {
                        "id": "trn:rolling-stock:1234",
                        "railwayCompanyId": "trn:railway-company:fs",
                        "seriesCode": "E.646",
                        "locomotiveType": "ELECTRIC_LOCOMOTIVE",
                    }
                ],
            },
        }
        self.assertEqual(self.schema.validate_document(document), [])

        document["railwayModel"]["category"] = "NOT_A_CATEGORY"
        issues = self.schema.validate_document(document)
        self.assertTrue(issues)
        self.assertEqual(issues[0].location, "$.railwayModel.category")

    def test_schema_constraints_validate_individual_prompt_values(self) -> None:
        self.assertTrue(
            self.schema.validate_value("not-an-epoch", "railwayModel", "epoch")
        )
        self.assertTrue(
            self.schema.validate_value(
                -1,
                "railwayModel",
                "rollingStocks",
                "items",
                "technicalMinimumRadiusMm",
            )
        )
        self.assertEqual(
            self.schema.required("railwayModel"),
            (
                "id",
                "manufacturerId",
                "productCode",
                "description",
                "scale",
                "epoch",
                "category",
                "powerMethod",
            ),
        )

    def test_rolling_stock_length_accepts_only_explicit_units(self) -> None:
        self.assertEqual(
            self.schema.validate_value(
                {
                    "railwayCompanyId": "trn:railway-company:fs",
                    "seriesCode": "E.646",
                    "lengthMillimeters": 303,
                },
                "railwayModel",
                "rollingStocks",
                "items",
            ),
            [],
        )
        issues = self.schema.validate_value(
            {
                "railwayCompanyId": "trn:railway-company:fs",
                "seriesCode": "E.646",
                "length": 303,
            },
            "railwayModel",
            "rollingStocks",
            "items",
        )
        self.assertTrue(issues)
        self.assertIn("Additional properties are not allowed", issues[0].message)


if __name__ == "__main__":
    unittest.main()
