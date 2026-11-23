import unittest

from streamlit.testing.v1 import AppTest

from src.components.ui_components import (
    LOGO_PATH,
    MASCOT_PATH,
    _logo_data_uri,
    _mascot_data_uri,
)


class BrandingTests(unittest.TestCase):
    def test_logo_asset_is_available_for_shared_component(self):
        self.assertTrue(LOGO_PATH.is_file())
        self.assertTrue(_logo_data_uri().startswith("data:image/png;base64,"))
        self.assertTrue(MASCOT_PATH.is_file())
        self.assertTrue(_mascot_data_uri().startswith("data:image/png;base64,"))

    def test_header_persists_and_startup_splash_runs_once(self):
        app = AppTest.from_file(
            str(LOGO_PATH.parents[1] / "app.py"), default_timeout=15
        ).run()
        self.assertFalse(app.exception)

        values = [item.value for item in app.markdown]
        self.assertEqual(
            sum('<div class="navbar-brand"' in value for value in values), 1
        )
        self.assertIn("AI-powered civic assistant", "".join(values))
        self.assertIn("navbar-language", "".join(values))
        self.assertIn("background-image:url(", "".join(values))
        self.assertEqual(len(app.image), 1)
        self.assertEqual(
            sum('<div class="startup-splash"' in value for value in values), 1
        )

        app.run()
        values = [item.value for item in app.markdown]
        self.assertEqual(
            sum('<div class="navbar-brand"' in value for value in values), 1
        )
        self.assertFalse(
            any('<div class="startup-splash"' in value for value in values)
        )

        for page in (
            "Home",
            "How it works",
            "Understand a Scheme",
            "Scheme Analysis",
            "Eligibility Checker",
            "Ask SchemeSathi",
        ):
            navigation = next(radio for radio in app.radio if radio.key == "active_page")
            navigation.set_value(page).run()
            self.assertFalse(app.exception, [error.value for error in app.exception])
            self.assertEqual(app.session_state["active_page"], page)
            values = [item.value for item in app.markdown]
            self.assertEqual(
                sum('<div class="navbar-brand"' in value for value in values), 1
            )

        app.selectbox[0].set_value("Telugu").run()
        values = [item.value for item in app.markdown]
        self.assertIn('<span class="navbar-language">తెలుగు</span>', "".join(values))
        style = next(value for value in values if "<style>" in value)
        self.assertIn("@media (max-width:640px)", style)
        self.assertIn("prefers-reduced-motion: reduce", style)
        self.assertIn('label[data-testid="stRadioOption"][data-selected="true"]', style)
        self.assertIn(".st-key-sidebar_footer", style)


if __name__ == "__main__":
    unittest.main()
