from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

from src.components.ui_components import (
    DISCLAIMER,
    LOGO_PATH,
    apply_styles,
    brand,
    footer,
    section_heading,
    startup_splash,
)
from src.components.localization import language_label, translate
from src.services.ai_service import (
    AIServiceError,
    answer_general_question,
    answer_question,
    analyze_image,
    analyze_notice,
    check_eligibility,
    translate_analysis,
)
from src.utils.document_parser import (
    DocumentError,
    extract_notice,
    prepare_notice_image,
    validate_notice,
)

st.set_page_config(
    page_title=translate(
        "SchemeSathi AI — Government schemes made simple",
        st.session_state.get("language", "English"),
    ),
    page_icon=str(LOGO_PATH),
    layout="wide",
    initial_sidebar_state="auto",
)
apply_styles()

PAGES = [
    "Home",
    "How it works",
    "Understand a Scheme",
    "Scheme Analysis",
    "Eligibility Checker",
    "Ask SchemeSathi",
]
PAGE_ICONS = {
    "Home": "home",
    "How it works": "lightbulb",
    "Understand a Scheme": "upload_file",
    "Scheme Analysis": "description",
    "Eligibility Checker": "fact_check",
    "Ask SchemeSathi": "chat",
}
PAGE_LABELS = {
    "How it works": "How It Works",
}
FILE_UPLOAD_KEY = "notice_file_upload"
CAMERA_CAPTURE_KEY = "notice_camera_capture"
SAMPLE_NOTICE_HEADER = (
    "Sample notice for interface testing only — not an official scheme."
)
SAMPLE_NOTICE_BODY = (
    "The Community Learning Grant is administered by the Example Education Department. "
    "It supports eligible full-time undergraduate students enrolled in a recognized college. "
    "Applicants must be residents of Example State and have annual family income not "
    "exceeding ₹2,00,000. Applicants must submit proof of enrollment and an income "
    "certificate. Applications open on 1 June 2026 and close on 30 June 2026. Apply "
    "through the college student welfare office. No official application URL is included "
    "in this sample."
)


def _go_to(page: str) -> None:
    st.session_state["active_page"] = page


def _t(text: str, **values: Any) -> str:
    return translate(text, st.session_state.get("language", "English"), **values)


def _format_page_label(page: str) -> str:
    label = PAGE_LABELS.get(page, page)
    return f":material/{PAGE_ICONS[page]}:  {_t(label)}"


def _request_navigation(page: str) -> None:
    st.session_state["pending_navigation"] = page


def _reset_session() -> None:
    for key in (
        "analysis",
        "notice_text",
        "translations",
        "chat_history",
        "chat_open",
        "chat_request_in_progress",
        "eligibility_result",
        "pasted_notice",
        "pasted_notice_value",
        "upload_mode",
        "analysis_language",
        FILE_UPLOAD_KEY,
        CAMERA_CAPTURE_KEY,
        "document_input",
    ):
        st.session_state.pop(key, None)
    for key in list(st.session_state.keys()):
        if key.startswith("doc_check_") or key.startswith("eligibility_answer_"):
            st.session_state.pop(key, None)


def _initialize_state() -> None:
    st.session_state.setdefault("active_page", "Home")
    st.session_state.setdefault("translations", {})
    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("chat_open", False)
    st.session_state.setdefault("chat_request_in_progress", False)
    context_key = _chat_context_key()
    for exchange in st.session_state["chat_history"]:
        if isinstance(exchange, dict):
            exchange.setdefault("context_key", context_key)


def _show_error(error: Exception) -> None:
    st.error(_t(str(error)))


def _clear_analysis_for_document_change() -> None:
    for key in (
        "analysis",
        "analysis_language",
        "notice_text",
        "translations",
        "eligibility_result",
    ):
        st.session_state.pop(key, None)


def _file_upload_changed() -> None:
    uploaded = st.session_state.get(FILE_UPLOAD_KEY)
    if uploaded is None:
        selected = st.session_state.get("document_input")
        if selected and selected.get("kind") == "file":
            st.session_state.pop("document_input", None)
    else:
        st.session_state["document_input"] = {
            "kind": "file",
            "filename": uploaded.name,
            "content": uploaded.getvalue(),
        }
    st.session_state.pop(CAMERA_CAPTURE_KEY, None)
    _clear_analysis_for_document_change()


def _input_mode_changed() -> None:
    mode = st.session_state.get("upload_mode")
    selected = st.session_state.get("document_input")
    if mode == "Upload from Gallery":
        st.session_state.pop(CAMERA_CAPTURE_KEY, None)
        if selected and selected.get("kind") == "camera":
            st.session_state.pop("document_input", None)
    elif mode == "Use Camera":
        st.session_state.pop(FILE_UPLOAD_KEY, None)
        if selected and selected.get("kind") == "file":
            st.session_state.pop("document_input", None)
    else:
        st.session_state.pop(FILE_UPLOAD_KEY, None)
        st.session_state.pop(CAMERA_CAPTURE_KEY, None)
        st.session_state.pop("document_input", None)
    _clear_analysis_for_document_change()


def _camera_capture_changed() -> None:
    captured = st.session_state.get(CAMERA_CAPTURE_KEY)
    if captured is None:
        selected = st.session_state.get("document_input")
        if selected and selected.get("kind") == "camera":
            st.session_state.pop("document_input", None)
    else:
        st.session_state["document_input"] = {
            "kind": "camera",
            "filename": "camera.jpg",
            "content": captured.getvalue(),
        }
    st.session_state.pop(FILE_UPLOAD_KEY, None)
    _clear_analysis_for_document_change()


def _clear_selected_document() -> None:
    st.session_state.pop(FILE_UPLOAD_KEY, None)
    st.session_state.pop(CAMERA_CAPTURE_KEY, None)
    st.session_state.pop("document_input", None)
    _clear_analysis_for_document_change()


def _analysis() -> dict[str, Any] | None:
    result = st.session_state.get("analysis")
    return result if isinstance(result, dict) else None


def _display_analysis(analysis: dict[str, Any]) -> dict[str, Any]:
    language = st.session_state.get("language", "English")
    if language == st.session_state.get("analysis_language", "English"):
        return analysis
    translations = st.session_state.setdefault("translations", {})
    if language not in translations:
        try:
            with st.spinner(
                _t(
                    "Preparing the {language} explanation…",
                    language=_t(language),
                )
            ):
                translations[language] = translate_analysis(analysis, language)
        except AIServiceError as error:
            _show_error(error)
            st.info(_t("Showing the original English analysis instead."))
            return analysis
    return translations[language]


def _clear_eligibility_result() -> None:
    st.session_state.pop("eligibility_result", None)


def _toggle_chat() -> None:
    st.session_state["chat_open"] = not st.session_state.get("chat_open", False)


def _minimize_chat() -> None:
    st.session_state["chat_open"] = False


def _clear_chat_history() -> None:
    st.session_state["chat_history"] = []


def _notice() -> str:
    return str(st.session_state.get("notice_text", ""))


def _chat_context_key() -> str:
    analysis = _analysis()
    if analysis is None:
        return "general"
    context = _notice().strip() or str(analysis.get("scheme_name", ""))
    return hashlib.sha256(context.encode("utf-8")).hexdigest()


def _chat_history_for_current_context() -> list[dict[str, Any]]:
    context_key = _chat_context_key()
    return [
        exchange
        for exchange in st.session_state.get("chat_history", [])
        if isinstance(exchange, dict) and exchange.get("context_key") == context_key
    ]


def render_home() -> None:
    st.markdown(
        f"""
        <section class="hero">
          <div class="eyebrow">{_t("Clear information. Confident next steps.")}</div>
          <h1>{_t("Government schemes made simple.")}</h1>
          <p>{_t("Understand benefits, eligibility, required documents, and how to apply—without getting lost in official language. Start with a government notice and get a clear explanation in English, Telugu, or Hindi.")}</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    left, right = st.columns([1, 1], gap="medium")
    with left:
        st.button(
            _t("Understand a Scheme"),
            type="primary",
            on_click=_go_to,
            args=("Understand a Scheme",),
            use_container_width=True,
        )
    with right:
        st.button(
            _t("See How It Works"),
            on_click=_go_to,
            args=("How it works",),
            use_container_width=True,
        )

    st.write("")
    st.markdown(
        f'<h2 class="section-title">{_t("A clear path from notice to action")}</h2>',
        unsafe_allow_html=True,
    )
    columns = st.columns(3)
    cards = [
        (
            "01 · Share the notice",
            "Upload a PDF or image, capture a readable photo, or paste the notice text.",
        ),
        (
            "02 · Understand the details",
            "Review the benefits, eligibility, important dates, and application steps.",
        ),
        (
            "03 · Prepare with confidence",
            "Use the document checklist, compare your details, or ask a question.",
        ),
    ]
    for column, (title, body) in zip(columns, cards):
        with column:
            st.markdown(
                f'<div class="info-card"><div class="card-mark"></div>'
                f'<h3>{_t(title)}</h3><p>{_t(body)}</p></div>',
                unsafe_allow_html=True,
            )

    st.write("")
    st.markdown(
        f'<h2 class="section-title">{_t("A simpler way to read a notice")}</h2>',
        unsafe_allow_html=True,
    )
    before, after = st.columns(2)
    with before:
        st.markdown(
            f'<div class="sample"><div class="sample-label">{_t("Illustrative official wording")}</div>'
            f'<p>{_t("“Applicants shall furnish proof of enrollment and an income certificate.”")}</p>'
            "</div>",
            unsafe_allow_html=True,
        )
    with after:
        st.markdown(
            f'<div class="sample"><div class="sample-label">{_t("In plain language")}</div>'
            f"<p>{_t('Prepare your proof of enrollment and income certificate before applying.')}</p>"
            "</div>",
            unsafe_allow_html=True,
        )
    st.caption(
        _t("Illustrative example only; not an analysis of a real government scheme.")
    )
    st.write("")
    st.markdown(
        f'<h2 class="section-title">{_t("Tools to help you take the next step")}</h2>',
        unsafe_allow_html=True,
    )
    eligibility_col, questions_col = st.columns(2)
    with eligibility_col:
        st.markdown(
            f'<div class="info-card"><h3>{_t("Check eligibility")}</h3>'
            f'<p>{_t("Compare your answers with criteria explicitly stated in the notice.")}</p></div>',
            unsafe_allow_html=True,
        )
        st.button(
            _t("Open Eligibility Checker"),
            on_click=_go_to,
            args=("Eligibility Checker",),
            use_container_width=True,
        )
    with questions_col:
        st.markdown(
            f'<div class="info-card"><h3>{_t("Ask SchemeSathi")}</h3>'
            f'<p>{_t("Ask a focused question and get an answer grounded in the notice.")}</p></div>',
            unsafe_allow_html=True,
        )
        st.button(
            _t("Ask about a scheme"),
            on_click=_go_to,
            args=("Ask SchemeSathi",),
            use_container_width=True,
        )
    if st.session_state.pop("show_how", False):
        st.info(
            _t("Upload or paste a notice, choose Analyze Scheme, then explore the structured summary, eligibility checker, and notice-based Q&A.")
        )
    footer()


def _load_sample() -> None:
    sample_notice = f"{_t(SAMPLE_NOTICE_HEADER)}\n\n{_t(SAMPLE_NOTICE_BODY)}"
    st.session_state["pasted_notice"] = sample_notice
    st.session_state["pasted_notice_value"] = sample_notice


def _paste_changed() -> None:
    st.session_state["pasted_notice_value"] = st.session_state.get("pasted_notice", "")


def _analyze_current_notice(
    source_text: str = "",
    image_bytes: bytes | None = None,
    mime_type: str | None = None,
) -> None:
    language = st.session_state.get("language", "English")
    try:
        if image_bytes is not None:
            if not mime_type:
                raise DocumentError("The notice image format could not be identified.")
            with st.spinner(_t("Reading the notice image and preparing a grounded summary…")):
                result, text = analyze_image(image_bytes, mime_type, language)
        else:
            text = validate_notice(source_text)
            with st.spinner(_t("Reading the notice and preparing a source-grounded summary…")):
                result = analyze_notice(text, language)
    except (DocumentError, AIServiceError) as error:
        _show_error(error)
        return
    st.session_state["notice_text"] = text
    st.session_state["analysis"] = result
    st.session_state["analysis_language"] = language
    st.session_state["translations"] = {language: result}
    st.session_state.pop("eligibility_result", None)
    st.success(
        _t("Analysis complete. Review the extracted information before acting on it.")
    )
    _request_navigation("Scheme Analysis")
    st.rerun()


def render_understand() -> None:
    section_heading(
        "Understand a Scheme",
        "Add an official notice. Nothing is analyzed until you select Analyze Scheme.",
    )
    st.markdown(
        f'<div class="privacy-note">{_t("Privacy: notice text is sent to the configured Google Gemini API for analysis. Uploaded documents are processed in memory and are not saved by this app.")}</div>',
        unsafe_allow_html=True,
    )
    st.write("")
    if "upload_mode" not in st.session_state:
        selected = st.session_state.get("document_input")
        restored_mode = (
            "Use Camera"
            if selected and selected.get("kind") == "camera"
            else "Upload from Gallery"
        )
        st.session_state["upload_mode"] = restored_mode
    mode = st.radio(
        _t("Choose how to provide the notice"),
        ["Upload from Gallery", "Use Camera", "Paste Notice Text"],
        horizontal=True,
        key="upload_mode",
        on_change=_input_mode_changed,
        format_func=_t,
    )
    source_text = ""
    image_bytes = None
    mime_type = None
    uploaded = None
    captured = None
    upload_content = None
    camera_content = None
    if mode == "Upload from Gallery":
        st.markdown(f"#### {_t('Upload from Gallery')}")
        uploaded = st.file_uploader(
            _t("Upload a PDF or image of the government notice"),
            type=["pdf", "txt", "png", "jpg", "jpeg", "webp"],
            help=_t("PDF, UTF-8 TXT, PNG, JPG, and WEBP files up to 10 MB."),
            key=FILE_UPLOAD_KEY,
            on_change=_file_upload_changed,
        )
        saved_document = st.session_state.get("document_input")
        upload_content = (
            (uploaded.name, uploaded.getvalue())
            if uploaded is not None
            else (
                (saved_document["filename"], saved_document["content"])
                if saved_document and saved_document.get("kind") == "file"
                else None
            )
        )
        if upload_content is not None:
            filename, uploaded_bytes = upload_content
            if uploaded is None:
                st.caption(
                    _t("Selected file (restored): **{filename}**", filename=filename)
                )
            else:
                st.caption(_t("Selected file: **{filename}**", filename=filename))
            suffix = filename.rsplit(".", 1)[-1].lower()
            try:
                if suffix in {"png", "jpg", "jpeg", "webp"}:
                    image_bytes, mime_type = prepare_notice_image(uploaded_bytes)
                    st.image(
                        image_bytes,
                        caption=_t("Preview: {filename}", filename=filename),
                        use_container_width=True,
                    )
                else:
                    source_text = extract_notice(filename, uploaded_bytes)
                    with st.expander(_t("Preview extracted notice text"), expanded=False):
                        st.text_area(
                            _t("Extracted text"),
                            value=source_text,
                            height=260,
                            disabled=True,
                            label_visibility="collapsed",
                        )
            except DocumentError as error:
                _show_error(error)
        if upload_content is not None:
            st.button(_t("Clear selected document"), on_click=_clear_selected_document)
    elif mode == "Use Camera":
        st.markdown(f"#### {_t('Capture using camera')}")
        st.caption(_t("Keep the notice inside the camera frame and ensure the text is readable."))
        st.caption(_t("If camera access is unavailable or denied, switch to Upload from Gallery."))
        captured = st.camera_input(
            _t("Take a photo of the government notice"),
            key=CAMERA_CAPTURE_KEY,
            on_change=_camera_capture_changed,
        )
        saved_document = st.session_state.get("document_input")
        camera_content = (
            captured.getvalue()
            if captured is not None
            else (
                saved_document["content"]
                if saved_document and saved_document.get("kind") == "camera"
                else None
            )
        )
        if camera_content is not None:
            if captured is None:
                st.caption(_t("Camera photo restored for this session."))
            try:
                image_bytes, mime_type = prepare_notice_image(camera_content)
                st.image(
                    image_bytes,
                    caption=_t("Camera photo preview"),
                    use_container_width=True,
                )
            except DocumentError as error:
                _show_error(error)
            st.button(_t("Clear selected document"), on_click=_clear_selected_document)
    else:
        if "pasted_notice" not in st.session_state:
            st.session_state["pasted_notice"] = st.session_state.get(
                "pasted_notice_value", ""
            )
        st.text_area(
            _t("Paste the official scheme information"),
            height=280,
            placeholder=_t("Paste the notice text here…"),
            key="pasted_notice",
            on_change=_paste_changed,
        )
        source_text = st.session_state.get("pasted_notice", "")
        st.button(_t("Load sample notice"), on_click=_load_sample)
        st.caption(_t("The sample is fictional and only helps you explore the input interface."))

    if st.button(_t("Analyze Scheme"), type="primary", use_container_width=True):
        if image_bytes is not None:
            _analyze_current_notice(image_bytes=image_bytes, mime_type=mime_type)
        elif not source_text.strip():
            st.error(
                _t("Choose a file, capture a notice, or paste the notice text before analyzing.")
            )
        else:
            _analyze_current_notice(source_text)


def _display_list(title: str, values: list[str], empty_message: str) -> None:
    st.markdown(f"#### {_t(title)}")
    if values:
        for value in values:
            st.markdown(f"- {value}")
    else:
        st.markdown(
            f'<p class="muted">{_t(empty_message)}</p>',
            unsafe_allow_html=True,
        )


def _summary_text(analysis: dict[str, Any], notice: str) -> str:
    missing = _t("Not mentioned in the provided notice.")
    lines = [
        f"{_t('Scheme')}: {analysis['scheme_name'] or missing}",
        f"{_t('Department / authority')}: {analysis['department'] or missing}",
        "",
        _t("Overview"),
        analysis["overview"] or missing,
    ]
    for title, field in (
        ("Benefits", "benefits"),
        ("Eligibility", "eligibility"),
        ("Documents required", "documents"),
        ("How to apply", "application_steps"),
        ("Important dates", "important_dates"),
        ("Official URLs", "official_urls"),
        ("Missing information", "missing_information"),
    ):
        lines.extend(["", _t(title)])
        values = analysis[field]
        lines.extend(f"- {value}" for value in values)
        if not values:
            lines.append(f"- {missing}")
    lines.extend(["", _t("Source notice"), notice])
    return "\n".join(lines)


def render_analysis() -> None:
    analysis = _analysis()
    if not analysis:
        st.info(_t("Analyze a notice first to view its results."))
        st.button(
            _t("Go to Understand a Scheme"),
            type="primary",
            on_click=_go_to,
            args=("Understand a Scheme",),
        )
        return

    displayed = _display_analysis(analysis)

    st.markdown(f"## {displayed['scheme_name'] or _t('Scheme analysis')}")
    st.caption(
        _t(
            "Department / authority: {department} · Explanation language: {language}",
            department=displayed["department"] or _t("Not mentioned in the provided notice."),
            language=_t(st.session_state.get("language", "English")),
        )
    )

    overview_tab, benefits_tab, eligibility_tab, documents_tab, steps_tab = st.tabs(
        [
            _t("Overview"),
            _t("Benefits"),
            _t("Eligibility"),
            _t("Documents"),
            _t("Application Steps"),
        ]
    )
    with overview_tab:
        st.markdown(f"### {_t('Scheme Overview')}")
        st.write(displayed["overview"] or _t("Not mentioned in the provided notice."))
        overview_left, overview_right = st.columns(2)
        with overview_left:
            _display_list(
                "Benefits at a glance",
                displayed["benefits"],
                "Not mentioned in the provided notice.",
            )
            _display_list(
                "Eligibility at a glance",
                displayed["eligibility"],
                "Eligibility requirements are not mentioned in the provided notice.",
            )
        with overview_right:
            _display_list(
                "Important dates",
                displayed["important_dates"],
                "Not mentioned in the provided notice.",
            )
            _display_list(
                "Documents to prepare",
                displayed["documents"],
                "Required documents are not mentioned in the provided notice.",
            )
    with benefits_tab:
        _display_list(
            "Benefits",
            displayed["benefits"],
            "Benefits are not mentioned in the provided notice.",
        )
    with eligibility_tab:
        _display_list(
            "Who can apply?",
            displayed["eligibility"],
            "Eligibility requirements are not mentioned in the provided notice.",
        )
    with documents_tab:
        st.markdown(f"### {_t('Document checklist')}")
        if displayed["documents"]:
            analysis_id = hashlib.sha256(_notice().encode("utf-8")).hexdigest()[:10]
            checklist_keys = [
                f"doc_check_{analysis_id}_{index}"
                for index in range(len(displayed["documents"]))
            ]
            for key, document in zip(checklist_keys, displayed["documents"]):
                st.checkbox(document, key=key)
            completed = sum(
                bool(st.session_state.get(key, False)) for key in checklist_keys
            )
            total = len(checklist_keys)
            st.progress(
                completed / total,
                text=_t(
                    "{completed} of {total} documents prepared",
                    completed=completed,
                    total=total,
                ),
            )
            checklist = "\n".join(
                f"[{'x' if st.session_state.get(key, False) else ' '}] {document}"
                for key, document in zip(checklist_keys, displayed["documents"])
            )
            st.download_button(
                _t("Download checklist"),
                data=(
                    _t(
                        "{scheme} — document checklist",
                        scheme=displayed["scheme_name"] or _t("Scheme"),
                    )
                    + "\n\n"
                    f"{checklist}\n"
                ),
                file_name="schemesathi-checklist.txt",
                mime="text/plain",
            )
        else:
            st.caption(_t("Required documents are not mentioned in the provided notice."))
    with steps_tab:
        st.markdown(f"### {_t('How to apply')}")
        steps = displayed["application_steps"]
        if steps:
            for index, step in enumerate(steps, start=1):
                st.markdown(f"{index}. {step}")
        else:
            st.caption(_t("Application steps are not mentioned in the provided notice."))

    st.divider()
    st.markdown(f"### {_t('Official information')}")
    if displayed["official_urls"]:
        for url in displayed["official_urls"]:
            st.link_button(url, url)
    else:
        st.caption(_t("No official website or application URL was found in the notice."))

    st.write("")
    summary = _summary_text(displayed, _notice())
    download_col, copy_col = st.columns(2)
    with download_col:
        st.download_button(
            _t("Download summary"),
            data=summary,
            file_name="schemesathi-summary.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with copy_col:
        with st.popover(_t("Copy summary")):
            st.caption(_t("Use the copy button in the text block to copy this summary."))
            st.code(summary, language=None)

    with st.expander(_t("View source notice")):
        st.text(_notice())
    with st.expander(_t("What information may be missing?")):
        _display_list(
            "Not specified in the notice",
            displayed["missing_information"],
            "No additional missing information was identified.",
        )
    action_col, eligibility_col, ask_col = st.columns(3)
    with action_col:
        st.button(
            _t("Analyze another notice"),
            on_click=_go_to,
            args=("Understand a Scheme",),
            use_container_width=True,
        )
    with eligibility_col:
        st.button(
            _t("Check eligibility"),
            on_click=_go_to,
            args=("Eligibility Checker",),
            use_container_width=True,
        )
    with ask_col:
        st.button(
            _t("Ask a question"),
            on_click=_go_to,
            args=("Ask SchemeSathi",),
            use_container_width=True,
        )
    st.caption(_t(DISCLAIMER))


def render_eligibility() -> None:
    analysis = _analysis()
    if not analysis:
        st.info(_t("Analyze a notice first to check your answers against its criteria."))
        return
    section_heading(
        "Eligibility Checker",
        "Only answer what is relevant to the requirements found in the provided notice. "
        "No Aadhaar, bank, or account details are requested.",
    )
    criteria = analysis["eligibility"]
    if not criteria:
        st.warning(_t(
            "The notice does not provide specific eligibility criteria, so an eligibility comparison cannot be made."
        ))
        return
    displayed = _display_analysis(analysis)
    display_criteria = displayed["eligibility"]

    st.markdown(f"#### {_t('Requirements found in the notice')}")
    for item in display_criteria:
        st.markdown(f"- {item}")
    answers: dict[str, str] = {}
    with st.form("eligibility_form"):
        for index, criterion in enumerate(criteria):
            answer = st.text_input(
                _t(
                    "Your information for: {criterion}",
                    criterion=display_criteria[index],
                ),
                key=f"eligibility_answer_{index}",
                placeholder=_t("Answer only if you know; otherwise leave blank"),
            )
            answers[criterion] = answer
        submitted = st.form_submit_button(
            _t("Compare with notice"),
            type="primary",
            use_container_width=True,
        )
    if submitted:
        st.session_state.pop("eligibility_result", None)
        try:
            with st.spinner(_t("Comparing your answers with the notice…")):
                result = check_eligibility(
                    _notice(),
                    criteria,
                    answers,
                    st.session_state.get("language", "English"),
                )
            st.session_state["eligibility_result"] = result
        except AIServiceError as error:
            _show_error(error)

    result = st.session_state.get("eligibility_result")
    if result:
        st.write("")
        verdict_labels = {
            "Appears eligible": "Likely eligible",
            "Appears not eligible": "Eligibility criteria not met",
            "Cannot determine": "Cannot determine from the notice",
        }
        verdict_label = _t(
            verdict_labels.get(result["verdict"], result["verdict"])
        )
        if result["verdict"] == "Appears eligible":
            st.success(verdict_label)
        elif result["verdict"] == "Appears not eligible":
            st.error(verdict_label)
        else:
            st.warning(verdict_label)
        st.write(result["explanation"])
        for quote in result["supporting_quotes"]:
            st.markdown(f"> {quote}")
        st.caption(
            _t("This is an informational comparison, not official eligibility approval.")
        )


def _submit_question(question: str) -> None:
    if not question.strip():
        st.error(_t("Enter a question about the scheme."))
        return
    if st.session_state.get("chat_request_in_progress", False):
        return
    language = st.session_state.get("language", "English")
    history = [
        {"question": item["question"], "answer": item["answer"]}
        for item in _chat_history_for_current_context()[-6:]
    ]
    context_key = _chat_context_key()
    st.session_state["chat_request_in_progress"] = True
    try:
        analysis = _analysis()
        if analysis:
            with st.spinner(_t("Checking the provided notice…")):
                context = _summary_text(analysis, _notice())
                response = answer_question(
                    context,
                    question.strip(),
                    language,
                    history=history,
                )
        else:
            with st.spinner(_t("Preparing general guidance…")):
                response = answer_general_question(
                    question.strip(),
                    language,
                    history=history,
                )
        st.session_state["chat_history"].append(
            {
                "question": question.strip(),
                "answer": response["answer"],
                "quote": response["supporting_quote"],
                "is_general": analysis is None,
                "context_key": context_key,
            }
        )
    except AIServiceError as error:
        _show_error(error)
    finally:
        st.session_state["chat_request_in_progress"] = False


def _render_chat_messages(limit: int | None = None) -> None:
    history = _chat_history_for_current_context()
    if limit is not None:
        history = history[-limit:]
    if not history:
        with st.chat_message("assistant"):
            st.write(_t("Hello! I can help you understand government schemes and plan your next steps."))
        if not _analysis():
            st.caption(_t("I can answer general scheme questions. For details about a specific scheme, analyze its notice first."))
        else:
            st.caption(_t("Based on the currently analyzed notice."))
        return

    for exchange in history:
        with st.chat_message("user"):
            st.write(exchange["question"])
        with st.chat_message("assistant"):
            if exchange.get("is_general"):
                st.caption(_t("General guidance · not based on a specific notice"))
            st.write(exchange["answer"])
            if exchange.get("quote"):
                st.caption(_t("Supporting text from the notice:"))
                st.markdown(f"> {exchange['quote']}")


def _render_chat_controls(prefix: str) -> None:
    if st.button(
        _t("Clear conversation"),
        key=f"{prefix}_clear_conversation",
        icon=":material/delete_sweep:",
    ):
        _clear_chat_history()
        st.rerun()
    with st.form(f"{prefix}_chat_form", clear_on_submit=True):
        question = st.text_input(
            _t("Your question"),
            key=f"{prefix}_chat_input",
            placeholder=_t("Ask about eligibility, documents, deadlines, or next steps"),
        )
        submitted = st.form_submit_button(
            _t("Send"),
            type="primary",
            disabled=st.session_state.get("chat_request_in_progress", False),
        )
    if submitted:
        _submit_question(question)


def _render_floating_chat() -> None:
    with st.container(key="floating_chat"):
        if st.session_state.get("chat_open", False):
            with st.container(key="chat_panel"):
                title_column, minimize_column = st.columns([0.78, 0.22])
                with title_column:
                    st.markdown(
                        f"### :material/chat: {_t('SchemeSathi AI assistant')}"
                    )
                with minimize_column:
                    st.button(
                        _t("Minimize"),
                        key="minimize_floating_chat",
                        icon=":material/close:",
                        on_click=_minimize_chat,
                    )
                if _analysis():
                    st.caption(_t("Based on the currently analyzed notice."))
                else:
                    st.caption(_t("General guidance only. Please verify current details with the relevant official department."))
                _render_chat_messages(limit=8)
                _render_chat_controls("floating")
        st.button(
            _t("Open SchemeSathi chat") if not st.session_state.get("chat_open") else _t("Close chat"),
            key="floating_chat_toggle",
            icon=":material/chat:" if not st.session_state.get("chat_open") else ":material/close:",
            help=_t("Open SchemeSathi chat"),
            on_click=_toggle_chat,
        )


def render_ask() -> None:
    section_heading(
        "Ask SchemeSathi",
        "Ask about this notice. If it does not contain the answer, we will say so.",
    )
    if _analysis():
        st.caption(_t("Based on the currently analyzed notice."))
    else:
        st.caption(_t("General guidance only. Please verify current details with the relevant official department."))
    _render_chat_messages()
    _render_chat_controls("page")


def main() -> None:
    _initialize_state()
    startup_splash()
    pending_page = st.session_state.pop("pending_navigation", None)
    if pending_page in PAGES:
        st.session_state["active_page"] = pending_page
    with st.sidebar:
        st.markdown(
            f'<div class="sidebar-section-label">{_t("Navigation")}</div>',
            unsafe_allow_html=True,
        )
        st.radio(
            _t("Navigation"),
            PAGES,
            key="active_page",
            label_visibility="collapsed",
            format_func=_format_page_label,
        )
        st.markdown(
            f'<div class="sidebar-section-label">{_t("Preferences")}</div>',
            unsafe_allow_html=True,
        )
        st.selectbox(
            _t("Explanation language"),
            ["English", "Telugu", "Hindi"],
            key="language",
            on_change=_clear_eligibility_result,
            format_func=language_label,
        )
        with st.container(key="sidebar_footer"):
            if st.button(_t("Reset session data"), use_container_width=True):
                _reset_session()
                st.rerun()
            st.caption(_t("Your notice and answers stay in this browser session only."))

    brand(st.session_state.get("language", "English"))
    page = st.session_state["active_page"]
    if page == "Home":
        render_home()
    elif page == "Understand a Scheme":
        render_understand()
    elif page == "Scheme Analysis":
        render_analysis()
    elif page == "Eligibility Checker":
        render_eligibility()
    elif page == "Ask SchemeSathi":
        render_ask()
    elif page == "How it works":
        section_heading("How it works")
        st.markdown(
            f"1. {_t('Upload a PDF or image, capture a notice, or paste its text.')}\n"
            f"2. {_t('Select Analyze Scheme to request a source-grounded summary.')}\n"
            f"3. {_t('Review the criteria and dates against the original notice.')}\n"
            f"4. {_t('Optionally compare your answers or ask a question.')}\n\n"
            f"{_t('The model receives the notice text for analysis. Avoid uploading documents containing information you do not want sent to Google Gemini.')}"
        )
        st.button(
            _t("Start with a notice"),
            type="primary",
            on_click=_go_to,
            args=("Understand a Scheme",),
        )
        footer()
    _render_floating_chat()


if __name__ == "__main__":
    main()
