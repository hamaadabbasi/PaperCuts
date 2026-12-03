import unittest

from app.verify import verify_findings


def result(value, passage):
    return {
        "value": value,
        "passage": passage,
        "page": 1,
    }


class NumericVerificationTests(unittest.TestCase):
    def verify_result(self, value, passage):
        findings = {"results": [result(value, passage)]}
        verification = verify_findings(
            findings,
            [{"page": 1, "text": passage}],
        )
        return findings["results"][0], verification

    def test_accepts_the_complete_numeric_token(self):
        item, summary = self.verify_result("0.5", "The method achieved 0.5 accuracy.")

        self.assertTrue(item["mentioned_in_passage"])
        self.assertEqual(summary["mentioned_in_passage"], 1)

    def test_rejects_a_number_that_is_only_a_substring(self):
        item, summary = self.verify_result("5", "The method achieved 50% accuracy.")

        self.assertFalse(item["mentioned_in_passage"])
        self.assertEqual(summary["mentioned_in_passage"], 0)

    def test_rejects_a_decimal_that_is_only_a_substring(self):
        item, summary = self.verify_result("0.5", "The method achieved 0.05 accuracy.")

        self.assertFalse(item["mentioned_in_passage"])
        self.assertEqual(summary["mentioned_in_passage"], 0)


if __name__ == "__main__":
    unittest.main()
