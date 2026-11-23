"""Shared presentation helpers for the Streamlit interface."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path

import streamlit as st

from src.components.localization import language_label, translate


LOGO_PATH = Path(__file__).resolve().parents[2] / "assets" / "schemesathi_logo.png"
MASCOT_PATH = Path(__file__).resolve().parents[2] / "assets" / "schemesathi_mascot.png"

DISCLAIMER = (
    "SchemeSathi AI provides informational assistance based on the supplied notice. "
    "It is not an official government service and does not guarantee eligibility or "
    "approval. Please verify all details with the official department."
)


@lru_cache(maxsize=1)
def _logo_data_uri() -> str:
    if not LOGO_PATH.is_file():
        raise FileNotFoundError(
            f"SchemeSathi logo not found at {LOGO_PATH}. "
            "Place the logo at assets/schemesathi_logo.png."
        )
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@lru_cache(maxsize=1)
def _mascot_data_uri() -> str:
    if not MASCOT_PATH.is_file():
        raise FileNotFoundError(
            f"SchemeSathi mascot not found at {MASCOT_PATH}. "
            "Place the mascot at assets/schemesathi_mascot.png."
        )
    encoded = base64.b64encode(MASCOT_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def apply_styles() -> None:
    st.markdown(
        """
        <style>
        :root { --navy:#104c35; --blue:#176b45; --pale:#fffdf5; --line:#e6e1d3;
                --yellow:#f4c542; }
        .stApp { background:#fffdf5; color:#20352b; }
        [data-testid="stHeader"] { background:rgba(255,253,245,.9); }
        .block-container { max-width:1180px; padding-top:2rem; padding-bottom:6rem; }
        [data-testid="stSidebar"] {
          background:linear-gradient(180deg,#f5f8f2 0%,#fbfcf8 100%);
          border-right:1px solid #e1e9df;
        }
        .st-key-brand_navbar {
          margin:-.9rem -1rem 1.4rem; padding:.55rem 1rem .8rem;
          border-bottom:1px solid var(--line); background:rgba(255,253,245,.94);
        }
        .st-key-brand_navbar [data-testid="stHorizontalBlock"] {
          align-items:center; gap:.65rem; flex-wrap:nowrap;
        }
        .st-key-brand_navbar [data-testid="stColumn"]:first-child {
          flex:0 0 64px !important; min-width:64px !important;
        }
        .st-key-brand_navbar [data-testid="stColumn"]:nth-child(2) {
          flex:1 1 auto !important; min-width:0 !important;
        }
        .st-key-brand_navbar [data-testid="stColumn"]:nth-child(3) {
          flex:0 0 135px !important; min-width:135px !important;
        }
        .st-key-brand_navbar [data-testid="stImage"] img {
          display:block; width:64px; height:auto; object-fit:contain;
        }
        .navbar-brand { color:var(--navy); font-size:1.28rem; font-weight:760;
          letter-spacing:-.025em; line-height:1.2; }
        .navbar-tagline { margin-top:.12rem; color:#52665a; font-size:.88rem;
          line-height:1.35; }
        .navbar-meta { display:flex; flex-direction:column; justify-content:center;
          align-items:flex-end; gap:.28rem; white-space:normal; }
        .navbar-ai-label { color:#52665a; font-size:.72rem; line-height:1.2;
          text-align:right; }
        .navbar-language { padding:.28rem .62rem; border:1px solid #dce5d8;
          border-radius:999px; background:#fff; color:#176b45; font-size:.78rem;
          font-weight:700; }
        .sidebar-section-label { margin:.25rem 0 .45rem; color:#718174;
          font-size:.68rem; font-weight:750; letter-spacing:.12em;
          text-transform:uppercase; }
        [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {
          display:flex; flex-direction:column; gap:.16rem;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label {
          min-height:2.55rem; margin:0; padding:.48rem .58rem; border:1px solid transparent;
          border-radius:.68rem; color:#42594a; font-size:.91rem; transition:
          background .15s ease,border-color .15s ease,color .15s ease;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
          background:#edf3e9; color:#104c35;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"]
          label[data-testid="stRadioOption"][data-selected="true"] {
          border-color:#dbe7d8; background:#fff; box-shadow:0 2px 8px rgba(16,76,53,.06);
          color:#104c35; font-weight:700;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] [role="radio"] {
          color:#829486;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"]
          label[data-testid="stRadioOption"][data-selected="true"]
          [role="radio"] { color:#176b45; }
        [data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div {
          border-color:#dce5d8; border-radius:.62rem; background:#fff;
        }
        .st-key-sidebar_footer {
          margin-top:.85rem; padding-top:.7rem; border-top:1px solid #e1e9df;
        }
        .st-key-sidebar_footer div.stButton > button {
          min-height:2.45rem; border:1px solid #cbd9cc; background:#fff;
          color:#315a43; font-size:.86rem;
        }
        .hero { position:relative; overflow:hidden; padding:2.8rem 2.5rem;
                border:1px solid var(--line); border-radius:1.2rem;
                background:linear-gradient(120deg,#fff 55%,#fff9e7);
                box-shadow:0 12px 32px rgba(16,76,53,.06);
                animation:content-enter .48s ease-out both; }
        .hero:after { position:absolute; top:0; right:0; width:7px; height:100%;
                background:var(--yellow); content:""; }
        .eyebrow { color:var(--blue); font-size:.78rem; font-weight:700; letter-spacing:.1em;
                   text-transform:uppercase; }
        .hero h1 { max-width:760px; margin:.65rem 0; color:var(--navy);
                   font-size:clamp(2rem,4vw,3.35rem); line-height:1.1; letter-spacing:-.04em; }
        .hero p { max-width:690px; color:#52665a; font-size:1.08rem; line-height:1.65; }
        .section-title { color:var(--navy); letter-spacing:-.02em; }
        .info-card { height:100%; min-height:130px; padding:1.2rem; border:1px solid var(--line);
                     border-radius:1rem; background:#fff; transition:transform .18s ease,
                     box-shadow .18s ease,border-color .18s ease; }
        .info-card:hover { transform:translateY(-3px); border-color:#c9d7cb;
                           box-shadow:0 10px 24px rgba(16,76,53,.08); }
        .info-card h3 { margin:.25rem 0 .45rem; color:var(--navy); font-size:1.05rem; }
        .info-card p { margin:0; color:#52665a; line-height:1.55; }
        .card-mark { width:32px; height:4px; margin-bottom:.8rem; border-radius:5px;
                     background:var(--yellow); }
        .sample { padding:1.1rem 1.2rem; border-radius:.9rem; background:#fff;
                  border:1px solid var(--line); line-height:1.6; }
        .sample-label { color:var(--blue); font-weight:700; font-size:.75rem;
                        letter-spacing:.06em; text-transform:uppercase; }
        .privacy-note { padding:.85rem 1rem; border-left:3px solid var(--yellow);
                        border-radius:.25rem; background:#fff8df; color:#415b4c;
                        font-size:.9rem; }
        .result-card { padding:1.2rem; border:1px solid var(--line); border-radius:1rem;
                       background:white; }
        .muted { color:#637568; font-size:.92rem; }
        .footer { margin-top:3rem; padding-top:1.2rem; border-top:1px solid var(--line);
                  color:#667568; font-size:.86rem; line-height:1.6; }
        div.stButton > button, div.stDownloadButton > button { border-radius:.65rem;
          font-weight:650; min-height:2.7rem; transition:transform .15s ease,
          box-shadow .15s ease; }
        div.stButton > button:hover, div.stDownloadButton > button:hover {
          transform:translateY(-1px); box-shadow:0 5px 14px rgba(16,76,53,.12); }
        div.stButton > button:focus-visible, div.stDownloadButton > button:focus-visible {
          outline:3px solid var(--yellow); outline-offset:2px; }
        [data-testid="stSidebar"] [role="radiogroup"] { gap:.25rem; }
        [data-testid="stSidebar"] [role="radiogroup"] label {
          padding:.55rem .65rem; border-radius:.55rem; }
        [data-testid="stSidebar"] [role="radiogroup"] label:hover { background:#f4f7f1; }
        .st-key-floating_chat { position:fixed; right:1.1rem; bottom:1rem;
          z-index:999; width:auto; }
        .st-key-floating_chat .st-key-floating_chat_toggle button {
          position:relative; overflow:hidden;
          display:flex; align-items:center; justify-content:center;
          width:3.65rem; height:3.65rem; min-height:3.65rem; padding:0;
          border:2px solid #176b45; border-radius:50%; background:#fffdf5; color:transparent;
          box-shadow:0 8px 24px rgba(16,76,53,.25); font-size:0;
          transition:transform .18s ease,background .18s ease,box-shadow .18s ease;
        }
        .st-key-floating_chat .st-key-floating_chat_toggle button:hover {
          transform:translateY(-3px); border-color:#104c35; background:#fffdf5;
          box-shadow:0 12px 28px rgba(16,76,53,.32);
        }
        .st-key-floating_chat .st-key-floating_chat_toggle [data-testid="stIconMaterial"] {
          display:none;
        }
        .st-key-floating_chat .st-key-floating_chat_toggle button:before {
          position:absolute; inset:5px; border-radius:50%; content:"";
          background-position:center; background-repeat:no-repeat; background-size:contain;
          pointer-events:none;
        }
        .st-key-chat_panel {
          position:fixed; right:1.1rem; bottom:5.35rem; z-index:998;
          width:min(390px,calc(100vw - 2rem)) !important; max-height:72vh;
          overflow-y:auto; padding:1rem; border:1px solid #dce5d8;
          border-radius:1rem; background:#fff; box-shadow:0 18px 48px rgba(16,76,53,.2);
        }
        .st-key-chat_panel [data-testid="stChatMessage"] { padding:.65rem .8rem;
          border-radius:.85rem; }
        .st-key-chat_panel [data-testid="stChatMessageContent"] { font-size:.94rem; }
        .st-key-chat_panel .stButton button { min-height:2.25rem; }
        @keyframes content-enter { from { opacity:0; transform:translateY(8px); }
          to { opacity:1; transform:translateY(0); } }
        @media (prefers-reduced-motion: reduce) {
          *, *:before, *:after { scroll-behavior:auto !important;
            animation-duration:.01ms !important; animation-iteration-count:1 !important;
            transition-duration:.01ms !important; }
        }
        [data-testid="stMetric"] { padding:1rem; border:1px solid var(--line);
          border-radius:.8rem; background:#fff; }
        .startup-splash { position:fixed; inset:0; z-index:999999; display:flex;
          flex-direction:column; align-items:center; justify-content:center; gap:.45rem;
          background:#fffdf5; pointer-events:none; animation:splash-dismiss 1.05s ease-out forwards; }
        .splash-logo { width:clamp(148px, 28vw, 220px); height:auto; object-fit:contain;
          opacity:0; transform:translateY(10px);
          animation:logo-enter .5s ease-out .05s forwards; }
        .splash-name { color:#104c35; font-size:1.45rem; font-weight:760;
          letter-spacing:-.025em; opacity:0; animation:text-enter .42s ease-out .18s forwards; }
        .splash-tagline { color:#52665a; font-size:.98rem; opacity:0;
          animation:text-enter .42s ease-out .28s forwards; }
        .splash-loader { width:26px; height:26px; margin-top:.75rem; border-radius:50%;
          border:3px solid #f4c542; border-top-color:#176b45;
          animation:loader-turn .72s linear infinite, text-enter .35s ease-out .36s both; }
        @keyframes logo-enter { to { opacity:1; transform:translateY(0); } }
        @keyframes text-enter { from { opacity:0; transform:translateY(8px); }
          to { opacity:1; transform:translateY(0); } }
        @keyframes loader-turn { to { transform:rotate(360deg); } }
        @keyframes splash-dismiss { 0%,72% { opacity:1; visibility:visible; }
          100% { opacity:0; visibility:hidden; } }
        @media (prefers-reduced-motion: reduce) {
          .startup-splash { animation-duration:.15s; }
          .splash-logo, .splash-name, .splash-tagline, .splash-loader {
            animation-duration:.01ms; animation-delay:0ms; }
        }
        @media (max-width:640px) {
          .block-container { padding:1rem 1rem 2rem; }
          .hero { padding:1.6rem 1.1rem; border-radius:1rem; }
          .hero p { font-size:1rem; }
          .st-key-brand_navbar { margin:-.5rem -.4rem 1rem; padding:.45rem .4rem .65rem; }
          .st-key-brand_navbar [data-testid="stHorizontalBlock"] { gap:.4rem; }
          .st-key-brand_navbar [data-testid="stColumn"]:first-child {
            flex:0 0 52px !important; min-width:52px !important;
          }
          .st-key-brand_navbar [data-testid="stImage"] img { width:50px; }
          .st-key-brand_navbar [data-testid="stColumn"]:nth-child(2) {
            flex:1 1 auto !important; min-width:0 !important;
          }
          .st-key-brand_navbar [data-testid="stColumn"]:nth-child(3) {
            flex:0 0 74px !important; min-width:74px !important;
          }
          .navbar-brand { font-size:1.02rem; }
          .navbar-tagline { font-size:.74rem; }
          .navbar-ai-label { display:none; }
          .navbar-meta { gap:0; }
          .navbar-language { padding:.24rem .48rem; font-size:.72rem; }
          div.stButton > button, div.stDownloadButton > button { width:100%; }
          .block-container { padding-bottom:5.5rem; }
          .st-key-floating_chat { right:.65rem; bottom:.65rem; }
          .st-key-floating_chat .st-key-floating_chat_toggle button {
            width:3.35rem; height:3.35rem; min-height:3.35rem;
          }
          .st-key-floating_chat .st-key-floating_chat_toggle button:before { inset:4px; }
          .st-key-chat_panel {
            right:.5rem; bottom:4.55rem; width:calc(100vw - 1rem) !important;
            max-height:72vh; padding:.75rem;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<style>.st-key-floating_chat .st-key-floating_chat_toggle button:before'
        f'{{background-image:url("{_mascot_data_uri()}");}}</style>',
        unsafe_allow_html=True,
    )


def brand(language: str = "English") -> None:
    safe_language = html.escape(language_label(language))
    tagline = html.escape(translate("Government schemes made simple.", language))
    with st.container(key="brand_navbar"):
        logo_column, identity_column, details_column = st.columns(
            [0.09, 0.55, 0.36],
            vertical_alignment="center",
        )
        with logo_column:
            st.image(str(LOGO_PATH), width=64)
        with identity_column:
            st.markdown(
                '<div class="navbar-brand">SchemeSathi AI</div>'
                f'<div class="navbar-tagline">{tagline}</div>',
                unsafe_allow_html=True,
            )
        with details_column:
            st.markdown(
                '<div class="navbar-meta">'
                f'<span class="navbar-ai-label">{html.escape(translate("AI-powered civic assistant", language))}</span>'
                f'<span class="navbar-language">{safe_language}</span>'
                "</div>",
                unsafe_allow_html=True,
            )


def startup_splash() -> None:
    if st.session_state.get("startup_splash_shown", False):
        return
    st.session_state["startup_splash_shown"] = True
    image = _logo_data_uri()
    language = st.session_state.get("language", "English")
    st.markdown(
        f'<div class="startup-splash" role="status" aria-live="polite">'
        f'<img class="splash-logo" src="{image}" alt="SchemeSathi AI logo">'
        '<div class="splash-name">SchemeSathi AI</div>'
        f'<div class="splash-tagline">{html.escape(translate("Government schemes made simple.", language))}</div>'
        '<div class="splash-loader" aria-label="Loading"></div></div>',
        unsafe_allow_html=True,
    )


def section_heading(title: str, subtitle: str | None = None) -> None:
    language = st.session_state.get("language", "English")
    st.markdown(
        f'<h2 class="section-title">{translate(title, language)}</h2>',
        unsafe_allow_html=True,
    )
    if subtitle:
        st.caption(translate(subtitle, language))


def footer() -> None:
    language = st.session_state.get("language", "English")
    st.markdown(
        f'<div class="footer"><strong>SchemeSathi AI</strong> · '
        f'{translate("IDEA//FORGE · Civic Pulse, Digital Governance & Public Information", language)}'
        f'<br>{translate(DISCLAIMER, language)}</div>',
        unsafe_allow_html=True,
    )
