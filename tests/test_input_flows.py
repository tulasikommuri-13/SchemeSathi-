import hashlib
import unittest
from io import BytesIO
from unittest.mock import patch

import pymupdf as fitz
from PIL import Image
from streamlit.testing.v1 import AppTest

from src.components.localization import translate
from src.services import ai_service
from src.services.ai_service import SCHEME_SCHEMA

NOTICE = (
    "The learning grant supports full-time students. Applicants must provide proof "
    "of enrollment and apply through their college office."
)


def _image_bytes(format_name: str) -> bytes:
    output = BytesIO()
    Image.new("RGB", (640, 480), "white").save(output, format=format_name)
    return output.getvalue()


def _pdf_bytes() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), NOTICE)
    content = document.tobytes()
    document.close()
    return content


def _analysis_response(language: str, include_transcript: bool) -> dict:
    response = {
        **SCHEME_SCHEMA,
        "scheme_name": "Learning Grant",
        "department": "Education Department",
        "overview": f"Overview in {language}.",
        "benefits": ["Student support"],
        "eligibility": ["Full-time student"],
        "documents": ["Proof of enrollment"],
        "application_steps": ["Apply through the college office"],
        "important_dates": [],
        "official_urls": [],
        "missing_information": [],
    }
    if include_transcript:
        response["source_notice_text"] = NOTICE
    return response


class InputFlowTests(unittest.TestCase):
    @staticmethod
    def _radio(app, key):
        return next(radio for radio in app.radio if radio.key == key)

    def _select_option(self, app, key, options, index):
        radio = self._radio(app, key)
        radio.set_value(options[index]).run()

    def _navigate(self, app, page):
        pages = (
            "Home",
            "How it works",
            "Understand a Scheme",
            "Scheme Analysis",
            "Eligibility Checker",
            "Ask SchemeSathi",
        )
        self._select_option(app, "active_page", pages, pages.index(page))

    def _run_analysis(self, document=None, pasted=False, language="English"):
        app = AppTest.from_file(
            r"E:\IdeaForge\app.py", default_timeout=15
        )
        if document is not None:
            app.session_state["document_input"] = document
        app.run()
        self._navigate(app, "Understand a Scheme")

        if pasted:
            modes = ("Upload from Gallery", "Use Camera", "Paste Notice Text")
            self._select_option(app, "upload_mode", modes, 2)
            sample_button = translate("Load sample notice", "English")
            next(button for button in app.button if button.label == sample_button).click().run()
        else:
            if document["kind"] == "camera":
                self.assertEqual(len(app.get("camera_input")), 1)
                self.assertEqual(len(app.get("file_uploader")), 0)
            else:
                self.assertEqual(len(app.get("camera_input")), 0)
                uploader_types = {
                    suffix.lstrip(".")
                    for suffix in app.get("file_uploader")[0].proto.type
                }
                self.assertTrue(
                    {"pdf", "png", "jpg", "jpeg", "webp"}.issubset(uploader_types)
                )

        if language != "English":
            app.selectbox[0].set_value(language).run()

        is_image = bool(document and document["kind"] == "camera") or bool(
            document
            and document["kind"] == "file"
            and document["filename"].rsplit(".", 1)[-1].lower()
            in {"png", "jpg", "jpeg", "webp"}
        )
        response = _analysis_response(language, include_transcript=is_image)
        with patch.object(ai_service, "_generate_json", return_value=response) as generate:
            analyze_button = translate("Analyze Scheme", language)
            next(button for button in app.button if button.label == analyze_button).click().run()

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(app.session_state["analysis_language"], language)
        self.assertEqual(app.session_state["analysis"]["scheme_name"], "Learning Grant")
        self.assertIn(language, generate.call_args.args[0])
        if is_image:
            self.assertEqual(generate.call_args.kwargs["mime_type"], "image/jpeg")
        return app

    def test_pasted_notice_uses_results_and_supports_chatbot(self):
        app = self._run_analysis(pasted=True)
        self.assertIn("Community Learning Grant", app.session_state["notice_text"])
        self._navigate(app, "Ask SchemeSathi")
        next(field for field in app.text_input if field.key == "page_chat_input").set_value(
            "What documents should I prepare?"
        )
        with patch.object(
            ai_service,
            "_generate_json",
            return_value={
                "found": True,
                "answer": "Prepare proof of enrollment.",
                "supporting_quote": "Applicants must provide proof of enrollment.",
            },
        ):
            next(button for button in app.button if button.label == "Send").click().run()
        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(len(app.session_state["chat_history"]), 1)

    def test_chat_history_is_scoped_to_the_current_notice(self):
        app = self._run_analysis(pasted=True)
        first_context = hashlib.sha256(
            app.session_state["notice_text"].strip().encode("utf-8")
        ).hexdigest()
        app.session_state["chat_history"] = [
            {
                "question": "What did the previous scheme require?",
                "answer": "Prior scheme-only information.",
                "quote": "",
                "is_general": False,
                "context_key": first_context,
            }
        ]
        second_notice = (
            "The Rural Garden Grant supports small farms. Applicants must submit "
            "a land record to the district agriculture office by 15 August 2026."
        )
        app.session_state["notice_text"] = second_notice
        app.session_state["analysis"] = {
            **_analysis_response("English", include_transcript=False),
            "scheme_name": "Rural Garden Grant",
            "overview": "Support for small farms.",
            "eligibility": ["Small farms"],
            "documents": ["A land record"],
            "application_steps": ["Apply at the district agriculture office"],
            "important_dates": ["15 August 2026"],
        }
        app.session_state["active_page"] = "Ask SchemeSathi"
        app.session_state["chat_open"] = True
        app.run()
        next(
            field for field in app.text_input if field.key == "page_chat_input"
        ).set_value("What documents do I need?")

        with patch.object(
            ai_service,
            "_generate_json",
            return_value={
                "found": True,
                "answer": "Prepare a land record.",
                "supporting_quote": "Applicants must submit a land record to the district agriculture office by 15 August 2026.",
            },
        ) as generate:
            next(button for button in app.button if button.label == "Send").click().run()

        self.assertFalse(app.exception, [error.value for error in app.exception])
        prompt = generate.call_args.args[0]
        self.assertIn(second_notice, prompt)
        self.assertNotIn("Prior scheme-only information.", prompt)
        self.assertEqual(len(app.session_state["chat_history"]), 2)

    def test_pdf_upload_uses_shared_analysis_flow(self):
        self._run_analysis(
            {"kind": "file", "filename": "notice.pdf", "content": _pdf_bytes()}
        )

    def test_jpg_png_and_camera_images_use_shared_analysis_flow(self):
        for kind, filename, format_name in (
            ("file", "notice.jpg", "JPEG"),
            ("file", "notice.png", "PNG"),
            ("camera", "camera.jpg", "JPEG"),
        ):
            with self.subTest(source=filename):
                self._run_analysis(
                    {
                        "kind": kind,
                        "filename": filename,
                        "content": _image_bytes(format_name),
                    }
                )

    def test_telugu_and_hindi_are_sent_with_analysis_prompt(self):
        for language in ("Telugu", "Hindi"):
            with self.subTest(language=language):
                response = _analysis_response(language, include_transcript=False)
                with patch.object(
                    ai_service, "_generate_json", return_value=response
                ) as generate:
                    ai_service.analyze_notice(NOTICE, language)
                self.assertIn(language, generate.call_args.args[0])

    def test_floating_chat_answers_general_questions_and_keeps_history_on_language_change(self):
        app = AppTest.from_file(r"E:\IdeaForge\app.py", default_timeout=15).run()
        self.assertTrue(
            any(button.label == "Open SchemeSathi chat" for button in app.button)
        )
        next(
            button for button in app.button if button.label == "Open SchemeSathi chat"
        ).click().run()
        self.assertTrue(app.session_state["chat_open"])

        app.session_state["floating_chat_input"] = "How do I prepare to apply?"
        with patch.object(
            ai_service,
            "_generate_json",
            return_value={"answer": "General guidance response."},
        ) as generate:
            next(button for button in app.button if button.label == "Send").click().run()

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(len(app.session_state["chat_history"]), 1)
        self.assertTrue(app.session_state["chat_history"][0]["is_general"])
        self.assertIn("No scheme notice has been analyzed", generate.call_args.args[0])

        history = list(app.session_state["chat_history"])
        app.selectbox[0].set_value("Telugu").run()
        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(app.session_state["chat_history"], history)
        navigation = self._radio(app, "active_page")
        self.assertIn(translate("Home", "Telugu"), navigation.options[0])

    def test_language_change_preserves_analysis_and_chat_history(self):
        app = self._run_analysis(pasted=True)
        history = [{"question": "Existing question", "answer": "Existing answer"}]
        app.session_state["chat_history"] = history
        self._navigate(app, "Home")
        app.selectbox[0].set_value("Hindi").run()

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertIn("analysis", app.session_state)
        self.assertEqual(app.session_state["chat_history"], history)

    def test_floating_chat_clear_action_clears_history(self):
        app = AppTest.from_file(r"E:\IdeaForge\app.py", default_timeout=15)
        app.session_state["chat_open"] = True
        app.session_state["chat_history"] = [
            {"question": "Old question", "answer": "Old answer"}
        ]
        app.run()
        next(button for button in app.button if button.label == "Clear conversation").click().run()

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(app.session_state["chat_history"], [])
        self.assertTrue(app.session_state["chat_open"])

    def test_selected_document_survives_navigation_and_language_change(self):
        app = AppTest.from_file(r"E:\IdeaForge\app.py", default_timeout=15)
        document = {
            "kind": "file",
            "filename": "notice.pdf",
            "content": _pdf_bytes(),
        }
        app.session_state["document_input"] = document
        app.run()
        self._navigate(app, "Understand a Scheme")
        self._navigate(app, "How it works")
        self._navigate(app, "Understand a Scheme")
        app.selectbox[0].set_value("Telugu").run()
        self.assertEqual(app.session_state["document_input"], document)

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(app.session_state["document_input"], document)
        self.assertTrue(
            any(
                translate(
                    "Selected file (restored): **{filename}**",
                    "Telugu",
                    filename="notice.pdf",
                )
                == item.value
                for item in app.caption
            )
        )

    def test_camera_is_only_rendered_after_selecting_camera_mode(self):
        app = AppTest.from_file(r"E:\IdeaForge\app.py", default_timeout=15)
        app.run()
        self._navigate(app, "Understand a Scheme")
        self.assertEqual(len(app.get("file_uploader")), 1)
        self.assertEqual(len(app.get("camera_input")), 0)

        self._radio(app, "upload_mode").set_value("Use Camera").run()
        self.assertEqual(len(app.get("file_uploader")), 0)
        self.assertEqual(len(app.get("camera_input")), 1)

    def test_pasted_notice_survives_navigation(self):
        app = AppTest.from_file(r"E:\IdeaForge\app.py", default_timeout=15)
        app.run()
        self._navigate(app, "Understand a Scheme")
        self._select_option(
            app, "upload_mode", ("Upload from Gallery", "Use Camera", "Paste Notice Text"), 2
        )
        app.text_area[0].set_value(NOTICE).run()

        self._navigate(app, "How it works")
        self._navigate(app, "Understand a Scheme")
        self._select_option(
            app, "upload_mode", ("Upload from Gallery", "Use Camera", "Paste Notice Text"), 2
        )

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(app.text_area[0].value, NOTICE)

    def test_results_page_has_tabs_checklist_and_actions(self):
        app = self._run_analysis(pasted=True)
        self._navigate(app, "Scheme Analysis")

        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertEqual(
            [tab.label for tab in app.tabs],
            ["Overview", "Benefits", "Eligibility", "Documents", "Application Steps"],
        )
        self.assertTrue(
            any(
                button.label == "Download checklist"
                for button in app.tabs[3].download_button
            )
        )
        self.assertEqual(app.tabs[3].progress[0].value, 0.0)
        app.tabs[3].checkbox[0].check().run()
        self.assertEqual(app.tabs[3].progress[0].value, 100)
        self.assertTrue(
            any(
                button.label == "Download summary"
                for button in app.download_button
            )
        )
        self.assertTrue(
            any(button.label == "Analyze another notice" for button in app.button)
        )

    def test_reset_clears_document_and_analysis(self):
        app = self._run_analysis(
            {"kind": "file", "filename": "notice.pdf", "content": _pdf_bytes()}
        )
        app.session_state["chat_history"] = [
            {"question": "Old question", "answer": "Old answer"}
        ]
        self.assertIn("document_input", app.session_state)
        next(button for button in app.button if button.label == "Reset session data").click().run()
        self.assertFalse(app.exception, [error.value for error in app.exception])
        self.assertNotIn("document_input", app.session_state)
        self.assertNotIn("analysis", app.session_state)
        self.assertEqual(app.session_state["chat_history"], [])


if __name__ == "__main__":
    unittest.main()
