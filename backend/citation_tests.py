import unittest

from app.citations import rewrite_citations, valid_numbers


class CitationTests(unittest.TestCase):
    def test_valid_numbers_rejects_invalid_and_non_integral_values(self):
        self.assertEqual(valid_numbers([1, "2", 2.0, 2.5, 0, 4, True, "not-a-number"], 3), [1, 2])

    def test_rewrite_citations_renumbers_supported_sources(self):
        self.assertEqual(
            rewrite_citations("Supported [4] and [7].", {4: 1, 7: 2}),
            "Supported [1] and [2].",
        )

    def test_rewrite_citations_removes_unsupported_sources(self):
        self.assertEqual(
            rewrite_citations("Supported [4], invalid [99], and uncited [5].", {4: 1}),
            "Supported [1], invalid , and uncited .",
        )


if __name__ == "__main__":
    unittest.main()
