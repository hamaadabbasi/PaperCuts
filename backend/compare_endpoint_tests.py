import unittest

from fastapi.testclient import TestClient

import app.main as main


class CompareEndpointTests(unittest.TestCase):
    def setUp(self):
        main.papers.clear()
        main.papers.update({
            "paper-a": {
                "findings": {
                    "research_task": {"value": "classify text"},
                    "results": [{"value": "0.8", "page": 1, "passage": "Accuracy was 0.8."}],
                },
            },
            "paper-b": {
                "findings": {
                    "research_task": {"value": "classify text"},
                    "results": [{"value": "0.9", "page": 1, "passage": "Accuracy was 0.9."}],
                },
            },
        })
        self.client = TestClient(main.app)

    def tearDown(self):
        main.papers.clear()

    def test_compare_handles_optional_result_fields_missing(self):
        response = self.client.post(
            "/api/compare",
            json={"paper_a": "paper-a", "index_a": 0, "paper_b": "paper-b", "index_b": 0},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("metric not reported", response.json()["answer"])
        self.assertEqual(len(response.json()["sources"]), 2)

    def test_compare_rejects_an_unknown_result_index(self):
        response = self.client.post(
            "/api/compare",
            json={"paper_a": "paper-a", "index_a": 1, "paper_b": "paper-b", "index_b": 0},
        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
