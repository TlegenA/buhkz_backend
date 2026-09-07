"""In-process API tests: no main/lifespan, database, network or seed."""
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from routers.calculator import router


class TransportApiTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.payload = dict(tax_year=2026, engine_cc=2300, manufacture_year=2020,
                            acquired_on="2020-01-01")

    def tearDown(self):
        self.client.close()

    def test_calculation_and_serialization(self):
        response = self.client.post("/api/calculator/transport", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["tax"], 28050)
        self.assertEqual(response.json()["due_date"], "2027-04-01")
        self.assertEqual(response.json()["coefficient"], 1)

    def test_invalid_json_input(self):
        for value in [-1, 0, "abc", "2000", 1.5, None, True]:
            with self.subTest(value=value):
                response = self.client.post("/api/calculator/transport", json={**self.payload, "engine_cc": value})
                self.assertEqual(response.status_code, 422)

    def test_missing_2025_import_answer(self):
        response = self.client.post("/api/calculator/transport", json={**self.payload, "tax_year": 2025, "engine_cc": 3500})
        self.assertEqual(response.status_code, 422)

    def test_exemption_validation(self):
        response = self.client.post("/api/calculator/transport", json={**self.payload, "exemption": "mother"})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
