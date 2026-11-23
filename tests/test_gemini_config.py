import os
import unittest
from unittest.mock import MagicMock, patch

from src.services import ai_service
from google.genai.errors import APIError


class GeminiConfigurationTests(unittest.TestCase):
    def test_streamlit_secret_takes_precedence_over_environment(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "environment-test-key"}),
            patch("streamlit.secrets", {"GEMINI_API_KEY": "streamlit-test-key"}),
        ):
            self.assertEqual(ai_service._api_key(), "streamlit-test-key")

    def test_environment_key_is_fallback_when_secret_is_unavailable(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "environment-test-key"}),
            patch("streamlit.secrets", {}),
        ):
            self.assertEqual(ai_service._api_key(), "environment-test-key")

    def test_missing_key_raises_a_setup_message(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
            patch("streamlit.secrets", {}),
        ):
            with self.assertRaisesRegex(ai_service.AIServiceError, "GEMINI_API_KEY"):
                ai_service._client()

    def test_json_requests_construct_gemini_client_with_configured_key(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.return_value.text = '{"ok": true}'
        with (
            patch.object(ai_service, "_api_key", return_value="configured-test-key"),
            patch.object(ai_service.genai, "Client", return_value=client) as factory,
        ):
            self.assertEqual(ai_service._generate_json("test prompt"), {"ok": True})
        factory.assert_called_once_with(api_key="configured-test-key")
        client.__enter__.assert_called_once()
        client.__exit__.assert_called_once()

    def test_image_requests_send_the_image_within_the_open_client_scope(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.return_value.text = '{"ok": true}'
        with (
            patch.object(ai_service, "_api_key", return_value="configured-test-key"),
            patch.object(ai_service.genai, "Client", return_value=client),
        ):
            result = ai_service._generate_json(
                "analyze image", image_bytes=b"image-data", mime_type="image/jpeg"
            )
        self.assertEqual(result, {"ok": True})
        contents = client.models.generate_content.call_args.kwargs["contents"]
        self.assertEqual(contents[0], "analyze image")
        self.assertEqual(contents[1].inline_data.mime_type, "image/jpeg")
        client.__exit__.assert_called_once()

    def test_api_errors_are_converted_to_safe_user_messages(self):
        test_cases = (
            (401, {"error": {"message": "invalid API key"}}, "configured API key"),
            (429, {"error": {"message": "quota exceeded"}}, "quota"),
            (404, {"error": {"message": "model not found"}}, "model is unavailable"),
        )
        for status, response, expected_message in test_cases:
            with self.subTest(status=status):
                client = MagicMock()
                client.__enter__.return_value = client
                client.models.generate_content.side_effect = APIError(status, response)
                with (
                    patch.object(ai_service, "_api_key", return_value="configured-key"),
                    patch.object(ai_service.genai, "Client", return_value=client),
                ):
                    with self.assertRaisesRegex(ai_service.AIServiceError, expected_message):
                        ai_service._generate_json("test prompt")
                client.__exit__.assert_called_once()

    def test_closed_client_runtime_error_is_reported_without_traceback(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.side_effect = RuntimeError(
            "Cannot send a request, as the client has been closed."
        )
        with (
            patch.object(ai_service, "_api_key", return_value="configured-key"),
            patch.object(ai_service.genai, "Client", return_value=client),
        ):
            with self.assertRaisesRegex(ai_service.AIServiceError, "connection could not be opened"):
                ai_service._generate_json("test prompt")
        client.__exit__.assert_called_once()

    def test_analysis_hindi_translation_and_chat_use_shared_generator(self):
        analysis = {
            **ai_service.SCHEME_SCHEMA,
            "scheme_name": "Test Scheme",
            "overview": "A test overview.",
        }
        chat_result = {
            "found": True,
            "answer": "Test answer.",
            "supporting_quote": "This is the supplied notice.",
        }
        source = "This is the supplied notice."
        with patch.object(
            ai_service,
            "_generate_json",
            side_effect=[analysis, analysis, chat_result],
        ) as generate:
            ai_service.analyze_notice(source, "Hindi")
            ai_service.translate_analysis(analysis, "Hindi")
            ai_service.answer_question(
                source,
                "What is this?",
                "Hindi",
                history=[{"question": "Earlier question", "answer": "Earlier answer"}],
            )

        self.assertEqual(generate.call_count, 3)
        prompts = [call.args[0] for call in generate.call_args_list]
        self.assertIn("Hindi", prompts[0])
        self.assertIn("Hindi", prompts[1])
        self.assertIn("Hindi", prompts[2])
        self.assertIn("Earlier question", prompts[2])
        self.assertIn(source, prompts[2])
        self.assertIn(
            "friendly, patient, multilingual",
            generate.call_args_list[2].kwargs["system_instruction"],
        )
        self.assertEqual(generate.call_args_list[2].kwargs["temperature"], 0.55)

    def test_chat_prompt_supports_application_guidance_and_personalized_eligibility(self):
        source = (
            "The Learning Grant supports undergraduate students. Applicants must be "
            "residents of Example State. Submit proof of enrollment to the college "
            "student welfare office by 30 June 2026."
        )
        with patch.object(
            ai_service,
            "_generate_json",
            return_value={
                "found": True,
                "answer": "Start with your enrollment proof.",
                "supporting_quote": "Submit proof of enrollment to the college student welfare office by 30 June 2026.",
            },
        ) as generate:
            result = ai_service.answer_question(
                source,
                "I want to apply for this scheme. What should I do first?",
                "English",
                history=[
                    {"question": "I am a student.", "answer": "Understood."},
                    {"question": "Which grant?", "answer": "The Learning Grant."},
                ],
            )

        self.assertIn("Start with your enrollment proof", result["answer"])
        prompt = generate.call_args.args[0]
        self.assertIn("numbered guide", prompt)
        self.assertIn("what the scheme is for", prompt)
        self.assertIn("documents explicitly required", prompt)
        self.assertIn("The supplied notice does not specify this.", prompt)
        self.assertIn("one or two most relevant questions", prompt)
        self.assertIn("I am a student.", prompt)
        self.assertIn("30 June 2026", prompt)
        self.assertIn(source, prompt)
        self.assertEqual(generate.call_args.kwargs["temperature"], 0.55)

    def test_unavailable_notice_detail_uses_the_model_answer_without_inventing_a_quote(self):
        answer = (
            "The supplied notice does not specify this. "
            "Please confirm with the relevant department."
        )
        with patch.object(
            ai_service,
            "_generate_json",
            return_value={
                "found": False,
                "answer": answer,
                "supporting_quote": "",
            },
        ):
            result = ai_service.answer_question(
                "The grant supports undergraduate students.",
                "Where do I apply?",
            )

        self.assertEqual(result, {"answer": answer, "supporting_quote": ""})

    def test_general_chat_uses_gemini_in_selected_language_with_history(self):
        history = [{"question": "Earlier question", "answer": "Earlier answer"}]
        with patch.object(
            ai_service,
            "_generate_json",
            return_value={"answer": "General guidance response."},
        ) as generate:
            result = ai_service.answer_general_question(
                "How do I prepare to apply?", "Telugu", history=history
            )

        self.assertEqual(result["answer"], "General guidance response.")
        prompt = generate.call_args.args[0]
        self.assertIn("Telugu", prompt)
        self.assertIn("No scheme notice has been analyzed", prompt)
        self.assertIn("Earlier question", prompt)
        self.assertIn(
            "friendly, patient, multilingual",
            generate.call_args.kwargs["system_instruction"],
        )
        self.assertEqual(generate.call_args.kwargs["temperature"], 0.55)

    def test_analysis_prompt_uses_telugu_when_selected(self):
        response = {
            **ai_service.SCHEME_SCHEMA,
            "scheme_name": "Learning Grant",
            "overview": "Telugu overview.",
        }
        with patch.object(ai_service, "_generate_json", return_value=response) as generate:
            ai_service.analyze_notice(
                "The learning grant supports full-time students.", "Telugu"
            )

        self.assertIn("Telugu", generate.call_args.args[0])

    def test_image_analysis_returns_transcription_and_selected_language(self):
        source = (
            "The learning grant supports full-time students. "
            "Applicants must provide proof of enrollment."
        )
        response = {
            **ai_service.SCHEME_SCHEMA,
            "scheme_name": "Learning Grant",
            "overview": "विद्यार्थियों के लिए अनुदान।",
            "source_notice_text": source,
        }
        with patch.object(ai_service, "_generate_json", return_value=response) as generate:
            result, transcript = ai_service.analyze_image(
                b"prepared-image", "image/jpeg", "Hindi"
            )

        self.assertEqual(transcript, source)
        self.assertEqual(result["scheme_name"], "Learning Grant")
        self.assertIn("Hindi", generate.call_args.args[0])
        self.assertEqual(generate.call_args.kwargs["image_bytes"], b"prepared-image")
        self.assertEqual(generate.call_args.kwargs["mime_type"], "image/jpeg")


if __name__ == "__main__":
    unittest.main()
