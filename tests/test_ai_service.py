import unittest

from src.services.ai_service import AIServiceError, SCHEME_SCHEMA, validate_analysis


class AIAnalysisValidationTests(unittest.TestCase):
    def valid_result(self):
        return {
            **SCHEME_SCHEMA,
            "scheme_name": "Learning Grant",
            "overview": "Supports students.",
            "official_urls": ["https://example.gov.in/apply"],
        }

    def test_accepts_well_formed_analysis_and_source_url(self):
        source = "Apply at https://example.gov.in/apply for details."
        result = validate_analysis(self.valid_result(), source)
        self.assertEqual(result["official_urls"], ["https://example.gov.in/apply"])

    def test_rejects_url_not_in_notice(self):
        with self.assertRaisesRegex(AIServiceError, "not in the notice"):
            validate_analysis(self.valid_result(), "No web address is provided here.")

    def test_rejects_missing_required_sections(self):
        result = self.valid_result()
        del result["eligibility"]
        with self.assertRaisesRegex(AIServiceError, "incomplete analysis"):
            validate_analysis(result, "A notice with sufficient text.")


if __name__ == "__main__":
    unittest.main()
