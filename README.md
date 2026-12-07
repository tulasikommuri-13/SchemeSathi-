# SchemeSathi AI

**Government schemes made simple.** SchemeSathi AI turns a supplied government notice
into a plain-language overview, eligibility criteria, document checklist, application
steps, dates, and source-grounded answers in English, Telugu, or Hindi. Supply a notice
as pasted text, PDF/TXT, PNG/JPG/WEBP upload, or a photo captured from the device camera.

The app is informational only; it is not an official government service and does not
guarantee eligibility or approval. Always verify details with the official department.

## Branding

The shared page header, one-time startup screen, and browser favicon use the supplied
logo at `assets/schemesathi_logo.png`. Keep that image file at this path when running or
deploying the app.

## Live App

Try the live application on Streamlit: [SchemeSathi AI](https://schemesathiai.streamlit.app/)

## Using the app

On the notice page, choose **Upload from Gallery**, **Use Camera**, or **Paste Notice
Text**. The camera is requested only after selecting **Use Camera**; uploading a file is
available as an alternative. Analysis results are organized into Overview, Benefits,
Eligibility, Documents, and Application Steps tabs. Mark documents as prepared and
download the checklist or a plain-text summary. After analyzing a notice, the floating
Ask SchemeSathi panel is available on the notice, results, and eligibility pages.

## Requirements

- Python 3.10 or later
- A Google Gemini API key for analysis, translation, eligibility comparisons, and Q&A

## Run locally

1. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Configure the key in `.streamlit/secrets.toml` (preferred):

   ```toml
   GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
   ```

   This file is excluded by `.gitignore`. As an alternative, set the
   `GEMINI_API_KEY` environment variable in PowerShell:

   ```powershell
   $env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
   ```

   Streamlit secrets take precedence; the environment variable is used only when a
   secret is unavailable.

4. Start the app:

   ```powershell
   streamlit run app.py
   ```

Without a key, the interface and document text extraction can be explored, but real
AI features remain disabled and display a setup message. The sample notice is fictional
and does not simulate an AI result.

Optionally set `GEMINI_MODEL` to a model available to your API key. The default is
`gemini-3.6-flash`.

## Streamlit Community Cloud deployment

1. Push this project to a public GitHub repository. Do not add API keys or
   `.streamlit/secrets.toml`.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from the
   repository, select `app.py` as the entry point, and deploy.
3. In the deployed app's **Settings → Secrets**, add:

   ```toml
   GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
   ```

4. Save the secret and reboot the app. Dependencies are installed from `requirements.txt`.

## Privacy and accuracy

The app does not persist uploaded files or eligibility answers to a database. Notice
text is sent to Google Gemini for requested analysis and follow-up features. Do not
submit sensitive personal information. The AI is instructed to use only the supplied
notice; quoted evidence is checked against the source before being displayed. Scan-only
PDFs without extractable text are not OCR-processed and must be provided as readable text.

## Testing

Run the focused checks with:

```powershell
python -m unittest discover -s tests -v
```
