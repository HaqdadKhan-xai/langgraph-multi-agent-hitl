
import base64
import html
import os
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
from langgraph.types import Command

from src import config
from src import tools
from src.graph import build_graph, get_pending_interrupt, make_initial_state

ASSETS_DIR = Path(__file__).parent / "assets"

st.set_page_config(
    page_title="PK Travel Studio — AI Pakistan Travel Booking",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def _img_to_data_uri(filename: str) -> str | None:
    path = ASSETS_DIR / filename
    if not path.exists():
        return None
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "image/jpeg")
    b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{b64}"


def _inject_light_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html { color-scheme: light !important; }

        html, body, .stApp, [data-testid="stAppViewContainer"], .main {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }

        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        [data-testid="stDecoration"] { display: none !important; }
        [data-testid="stToolbar"] button,
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="stExpandSidebarButton"] {
            color: #475569 !important;
        }


        .block-container,
        [data-testid="stMainBlockContainer"],
        [data-testid="stMain"] .block-container {
            max-width: 100% !important;
            width: 100% !important;
            padding-top: 1.15rem !important;
            padding-bottom: 0.8rem !important;
            padding-left: 1.4rem !important;
            padding-right: 1.4rem !important;
        }
        div[data-testid="stMarkdownContainer"] {
            margin-bottom: 0 !important;
        }
        .stMarkdown p { margin-bottom: 0.5rem; }
        h2 { font-size: 1.55rem !important; }
        h3 { font-size: 1.15rem !important; }

        @media (min-width: 769px) {
            section[data-testid="stSidebar"] {
                min-width: 292px !important;
                max-width: 292px !important;
                width: 292px !important;
                flex: 0 0 292px !important;
            }
            section[data-testid="stSidebar"] > div,
            section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
                width: 292px !important;
            }
        }
        section[data-testid="stSidebar"] {
            background: #F8FAFC !important;
            border-right: 1px solid #E2E8F0 !important;
        }
        section[data-testid="stSidebar"] .block-container {
            max-width: 100% !important;
            width: 100% !important;
            padding-top: 0.7rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
            padding-bottom: 0.7rem !important;
        }
        div[data-testid="stVerticalBlock"] { gap: 0.55rem !important; }
        section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
            gap: 0.45rem !important;
        }
        h2, h3, h4 {
            margin-top: 0.3rem !important;
            margin-bottom: 0.3rem !important;
        }
        .sidebar-title {
            color: #0F172A;
            font-size: 0.9rem;
            font-weight: 700;
            margin: 0.5rem 0 0.25rem;
            white-space: nowrap;
        }
        .sidebar-chip {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.3rem 0.6rem;
            margin-bottom: 0.25rem;
            font-size: 0.78rem;
            line-height: 1.3;
            color: #334155;
            overflow-wrap: anywhere;
        }
        .sidebar-chip.active {
            background: #FFF7F5;
            border-color: #FF8A75;
            color: #0F172A;
            font-weight: 600;
        }

        .stTextInput label, .stSelectbox label, .stNumberInput label, .stRadio label,
        section[data-testid="stSidebar"] label {
            color: #334155 !important;
            font-size: 0.78rem !important;
            font-weight: 600 !important;
        }

        [data-baseweb="input"],
        [data-baseweb="select"] > div {
            min-height: 38px !important;
            background: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            color: #0F172A !important;
        }
        [data-baseweb="input"] input,
        .stNumberInput input {
            background: transparent !important;
            border: none !important;
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
        }
        [data-baseweb="input"]:focus-within,
        [data-baseweb="select"] > div:focus-within {
            border-color: #FF6B6B !important;
            box-shadow: 0 0 0 3px rgba(255, 107, 107, 0.15) !important;
        }
        [data-baseweb="select"] span,
        [data-baseweb="select"] svg {
            color: #0F172A !important;
            fill: #0F172A !important;
        }
        [data-testid="stTextInput"] button {
            background: #FFFFFF !important;
            color: #475569 !important;
        }

        [data-testid="stNumberInput"] > div {
            background: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            overflow: hidden;
        }
        [data-testid="stNumberInputStepUp"],
        [data-testid="stNumberInputStepDown"] {
            background: #F8FAFC !important;
            color: #0F172A !important;
            border-left: 1px solid #E2E8F0 !important;
        }
        [data-testid="stNumberInputStepUp"]:hover,
        [data-testid="stNumberInputStepDown"]:hover {
            background: #FFF1EC !important;
        }

        [data-baseweb="popover"] [role="listbox"],
        [data-baseweb="menu"],
        ul[data-testid="stSelectboxVirtualDropdown"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 10px !important;
        }
        [data-baseweb="menu"] li,
        ul[data-testid="stSelectboxVirtualDropdown"] li {
            background: #FFFFFF !important;
            color: #0F172A !important;
        }
        [data-baseweb="menu"] li:hover,
        ul[data-testid="stSelectboxVirtualDropdown"] li:hover {
            background: #F1F5F9 !important;
        }
        ul[data-testid="stSelectboxVirtualDropdown"] li[aria-selected="true"] {
            background: #FFF1EC !important;
        }

        .stRadio div[role="radiogroup"] { gap: 0.4rem; }
        .stRadio div[role="radiogroup"] label {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.44rem 0.65rem;
            color: #0F172A !important;
        }
        .stRadio div[role="radiogroup"] label:has(input:checked) {
            background: #FFF7F5;
            border-color: #FF6B6B;
        }
        .stMarkdown, .stMarkdown p, .stMarkdown li {
            color: #0F172A !important;
            opacity: 1 !important;
        }

        .hero-box {
            background: linear-gradient(135deg, #FFF7F5 0%, #F8FAFC 55%, #ECFDF5 100%);
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 0.7rem 1.05rem;
            margin-bottom: 0.55rem;
        }
        .hero-badge {
            display: inline-block;
            background: #ECFDF5;
            border: 1px solid #A7F3D0;
            color: #0F766E !important;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            margin-bottom: 0.25rem;
        }
        .hero-title {
            font-size: 1.32rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0 0 0.12rem 0;
        }
        .hero-sub { color: #475569; font-size: 0.84rem; margin: 0; }

        .card-tile {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            overflow: hidden;
            height: 100%;
            display: flex;
            flex-direction: column;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .card-tile:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(15, 23, 42, 0.08);
        }
        .card-tile img {
            width: 100%;
            height: 70px;
            object-fit: cover;
            display: block;
        }
        .card-tile.logo-tile img {
            height: 60px;
            object-fit: contain;
            padding: 9px 18px;
            box-sizing: border-box;
            background: #FFFFFF;
        }
        .card-tile-body {
            padding: 0.34rem 0.6rem;
            font-size: 0.8rem;
            color: #0F172A;
        }
        .card-tile-sub { color: #64748B; font-size: 0.74rem; }

        div[data-testid="stButton"] > button,
        div[data-testid="stDownloadButton"] > button {
            min-height: 37px !important;
            border-radius: 9px !important;
            padding: 0.34rem 0.8rem !important;
        }
        div[data-testid="stButton"] > button p,
        div[data-testid="stDownloadButton"] > button p {
            white-space: nowrap !important;
            margin: 0 !important;
        }
        div[data-testid="stButton"] > button[kind="primary"],
        div[data-testid="stDownloadButton"] > button {
            background: linear-gradient(90deg, #FF9D6C 0%, #FF6B6B 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            font-weight: 600 !important;
            box-shadow: 0 2px 8px rgba(255, 107, 107, 0.22) !important;
        }
        div[data-testid="stButton"] > button[kind="primary"] *,
        div[data-testid="stDownloadButton"] > button * {
            color: #FFFFFF !important;
        }
        div[data-testid="stButton"] > button[kind="primary"]:hover {
            filter: brightness(1.04);
        }
        div[data-testid="stButton"] > button[kind="secondary"] {
            background: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
            font-weight: 500 !important;
        }
        div[data-testid="stButton"] > button[kind="secondary"]:hover {
            border-color: #FF8A75 !important;
            background: #FFF7F5 !important;
            color: #0F172A !important;
        }

        [data-testid="stExpander"] details {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 10px !important;
        }
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary * {
            color: #0F172A !important;
        }
        [data-testid="stAlert"] {
            background: #F1F5F9 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
        }
        [data-testid="stAlert"] * { color: #0F172A !important; }
        [data-testid="stJson"] {
            background: #F8FAFC !important;
            border-radius: 8px;
        }
        hr { border-color: #E2E8F0 !important; margin: 0.4rem 0 !important; }

        .ticket-card {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 12px;
            padding: 0.72rem 0.95rem;
            color: #0F172A;
            height: 100%;
        }
        .ticket-card h4 { margin: 0 0 0.4rem 0; color: #0F172A; font-size: 0.95rem; }
        .plan-card {
            background: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-left: 4px solid #FF6B6B;
            border-radius: 12px;
            padding: 0.8rem 1rem;
            color: #0F172A;
            font-size: 0.9rem;
            line-height: 1.52;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
            margin-top: 0.3rem;
        }
        .override-banner {
            background: #FFFBEB;
            border: 1px solid #F59E0B;
            color: #78350F;
            border-radius: 10px;
            padding: 0.5rem 0.85rem;
            margin-bottom: 0.55rem;
            font-weight: 600;
        }

        .run-log {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #FF6B6B;
            border-radius: 10px;
            padding: 0.6rem 0.85rem;
            font-size: 0.85rem;
            color: #475569;
        }
        .run-log div { padding: 0.14rem 0; }
        .run-log div:last-child { color: #0F172A; font-weight: 600; }

        .auto-saved-line {
            min-height: 37px;
            display: flex;
            align-items: center;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            color: #334155;
            border-radius: 9px;
            font-size: 0.85rem;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            padding: 0 0.7rem;
        }

        [data-testid="stTextArea"] textarea {
            background: #FFFFFF !important;
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
            font-size: 0.92rem !important;
        }
        .describe-label {
            color: #E11D48;
            font-size: 0.78rem;
            font-weight: 800;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            margin: 0.1rem 0 0.15rem;
        }
        div[class*="st-key-preset_"] > button {
            background: #FFF7F5 !important;
            border: 1px solid #FFD9CE !important;
            color: #0F172A !important;
            font-weight: 600 !important;
            min-height: 40px !important;
            border-radius: 999px !important;
            box-shadow: none !important;
        }
        div[class*="st-key-preset_"] > button:hover {
            background: #FFF1EC !important;
            border-color: #FF8A75 !important;
            color: #0F172A !important;
        }
        .trip-summary-line {
            color: #475569;
            font-size: 0.88rem;
            font-weight: 600;
            margin: 0 0 0.35rem;
        }
        .prompt-hint {
            color: #64748B;
            font-size: 0.78rem;
            margin-top: 0.25rem;
        }

        .user-prompt-line {
            width: fit-content;
            max-width: 82%;
            margin-left: auto;
            background: #FFF7F5;
            border: 1px solid #FF8A75;
            color: #0F172A;
            border-radius: 12px;
            padding: 0.55rem 0.8rem;
            font-size: 0.9rem;
            overflow-wrap: anywhere;
        }

        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #FFF7F5 0%, #FFFFFF 42%, #F0FDF9 100%) !important;
            border-right: 1px solid #F1D9D0 !important;
        }
        section[data-testid="stSidebar"] .block-container {
            max-width: 100% !important;
            width: 100% !important;
            padding-top: 0.85rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
            padding-bottom: 0.85rem !important;
        }
        section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
            gap: 0.55rem !important;
        }
        section[data-testid="stSidebar"] hr {
            border-color: #F1D9D0 !important;
            margin: 0.15rem 0 !important;
        }
        .brand-row {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 2px 0 2px 2px;
        }
        .brand-row img { flex: none; }
        .brand-name {
            color: #0F172A;
            font-size: 1rem;
            font-weight: 800;
            line-height: 1.15;
            white-space: nowrap;
        }
        .brand-sub {
            color: #64748B;
            font-size: 0.72rem;
            line-height: 1.2;
            white-space: nowrap;
        }
        section[data-testid="stSidebar"] .sidebar-title {
            color: #0F172A;
            font-size: 0.92rem;
            font-weight: 700;
            margin: 0.25rem 0 0;
            line-height: 1.3;
        }
        section[data-testid="stSidebar"] label {
            color: #334155 !important;
            font-size: 0.8rem !important;
            font-weight: 600 !important;
        }
        section[data-testid="stSidebar"] [data-baseweb="input"],
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {
            min-height: 40px !important;
            background: #FFFFFF !important;
            border: 1px solid #E5D5CE !important;
            border-radius: 10px !important;
            color: #0F172A !important;
        }
        section[data-testid="stSidebar"] [data-baseweb="input"] input {
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
        }
        section[data-testid="stSidebar"] [data-baseweb="select"] span,
        section[data-testid="stSidebar"] [data-baseweb="select"] svg {
            color: #0F172A !important;
            fill: #0F172A !important;
        }
        section[data-testid="stSidebar"] [data-testid="stTextInput"] button {
            background: transparent !important;
            color: #64748B !important;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"] {
            background: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #E5D5CE !important;
            font-weight: 600 !important;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"]:hover {
            background: #FFF7F5 !important;
            border-color: #FF8A75 !important;
            color: #0F172A !important;
        }
        .key-ok { color: #15803D; font-size: 0.76rem; line-height: 1.35; padding-left: 2px; }
        .key-missing { color: #DC2626; font-size: 0.76rem; line-height: 1.35; padding-left: 2px; }

        section[data-testid="stSidebar"] .sidebar-chip {
            background: #FFFFFF;
            border: 1px solid #EDE3DE;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
            border-radius: 10px;
            padding: 0.42rem 0.65rem;
            margin-bottom: 0;
            min-height: 37px;
            box-sizing: border-box;
            display: flex;
            align-items: center;
            gap: 0.55rem;
            font-size: 0.82rem;
            color: #1E293B;
        }
        section[data-testid="stSidebar"] .sidebar-chip.active {
            background: linear-gradient(90deg, #FFF1EC, #FFE4D6);
            border-color: #FF8A75;
            color: #0F172A;
            font-weight: 700;
        }
        .chip-icon {
            width: 24px;
            height: 24px;
            border-radius: 8px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex: none;
            font-size: 0.85rem;
        }
        .icon-blue { background: #DBEAFE; }
        .icon-orange { background: #FFEDD5; }
        .icon-teal { background: #CCFBF1; }
        .icon-purple { background: #F3E8FF; }
        .icon-pink { background: #FCE7F3; }
        .icon-green { background: #DCFCE7; }
        .icon-coral { background: #FFE4E0; }
        .icon-sky { background: #E0F2FE; }
        .powered-list {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }
        .agent-num {
            width: 24px;
            height: 24px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex: none;
            font-size: 0.76rem;
            font-weight: 700;
            color: #FFFFFF;
        }
        .num-sky { background: #0EA5E9; }
        .num-orange { background: #F97316; }
        .num-purple { background: #A855F7; }
        .num-green { background: #22C55E; }
        .num-coral { background: #FF6B6B; }
        .agent-name { flex: 1; }
        .thread-id-chip {
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-size: 0.8rem;
            background: #ECFDF5 !important;
            border-color: #6EE7B7 !important;
            color: #065F46 !important;
            justify-content: center;
            font-weight: 600;
        }
        section[data-testid="stSidebar"] [data-testid="stExpander"] details {
            background: #FFFFFF !important;
            border: 1px solid #EDE3DE !important;
            border-radius: 10px !important;
        }
        section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
        section[data-testid="stSidebar"] [data-testid="stExpander"] summary * {
            color: #0F172A !important;
        }
        section[data-testid="stSidebar"] [data-testid="stJson"] {
            background: #F8FAFC !important;
        }

        @media (max-height: 850px) {
            .hero-box { padding: 0.6rem 0.95rem; }
            .hero-title { font-size: 1.22rem; }
            .card-tile img { height: 58px; }
            .card-tile.logo-tile img { height: 50px; padding: 7px 16px; }
        }
        @media (max-width: 900px) {
            .block-container,
            [data-testid="stMainBlockContainer"] {
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }
            .hero-title { font-size: 1.3rem; }
        }


        @media (min-width: 769px) {
            .block-container,
            [data-testid="stMainBlockContainer"],
            [data-testid="stMain"] .block-container {
                padding-top: 0.55rem !important;
                padding-bottom: 0.4rem !important;
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }
            div[data-testid="stVerticalBlock"] { gap: 0.35rem !important; }
            [data-testid="stWidgetLabel"] { margin-bottom: 0.12rem !important; }
            [data-testid="stWidgetLabel"] p { font-size: 0.76rem !important; }
            hr { margin: 0.05rem 0 !important; }

            .hero-box { padding: 0.5rem 0.9rem; margin-bottom: 0; }
            .hero-badge { font-size: 0.64rem; padding: 0.08rem 0.5rem; margin-bottom: 0.15rem; }
            .hero-title { font-size: 1.14rem; margin-bottom: 0.05rem; }
            .hero-sub { font-size: 0.79rem; }

            .card-tile img { height: 54px; }
            .card-tile.logo-tile img { height: 42px; padding: 5px 14px; }
            .card-tile-body { padding: 0.24rem 0.55rem; font-size: 0.78rem; line-height: 1.25; }
            .card-tile-sub { font-size: 0.7rem; }

            [data-testid="stVerticalBlockBorderWrapper"] {
                padding: 0.5rem 0.75rem !important;
            }
            .describe-label { margin: 0 0 0.05rem; font-size: 0.72rem; }
            div[class*="st-key-preset_"] > button { min-height: 33px !important; }
            div[data-testid="stButton"] > button,
            div[data-testid="stDownloadButton"] > button {
                min-height: 33px !important;
                padding: 0.22rem 0.7rem !important;
            }
            [data-testid="stTextArea"] textarea {
                min-height: 52px !important;
                font-size: 0.87rem !important;
                padding: 0.45rem 0.6rem !important;
            }
            .prompt-hint { font-size: 0.72rem; margin-top: 0.05rem; }


            section[data-testid="stSidebar"] .block-container {
                padding-top: 0.55rem !important;
                padding-bottom: 0.5rem !important;
                padding-left: 0.85rem !important;
                padding-right: 0.85rem !important;
            }
            section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
                gap: 0.32rem !important;
            }
            .brand-name { font-size: 0.94rem; }
            .brand-sub { font-size: 0.68rem; }
            section[data-testid="stSidebar"] .sidebar-title {
                font-size: 0.84rem;
                margin: 0.08rem 0 0;
            }
            section[data-testid="stSidebar"] label { font-size: 0.76rem !important; }
            section[data-testid="stSidebar"] [data-baseweb="input"],
            section[data-testid="stSidebar"] [data-baseweb="select"] > div {
                min-height: 33px !important;
            }
            .key-ok, .key-missing { font-size: 0.7rem; line-height: 1.2; }
            section[data-testid="stSidebar"] .sidebar-chip {
                min-height: 28px;
                padding: 0.2rem 0.55rem;
                font-size: 0.78rem;
                gap: 0.45rem;
            }
            .chip-icon, .agent-num {
                width: 20px;
                height: 20px;
                border-radius: 6px;
                font-size: 0.7rem;
            }

            .powered-list {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 5px;
            }
            .powered-list .sidebar-chip {
                font-size: 0.68rem;
                padding: 0.18rem 0.4rem;
                gap: 0.32rem;
                white-space: nowrap;
            }
            section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
                padding: 0.35rem 0.6rem !important;
                font-size: 0.8rem !important;
            }
        }


        @media (min-width: 769px) {
            section[data-testid="stSidebar"] .block-container {
                padding-top: 0.45rem !important;
                padding-bottom: 0.4rem !important;
            }
            section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
                gap: 0.24rem !important;
            }
            section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] {
                margin-bottom: 0.05rem !important;
            }
            section[data-testid="stSidebar"] [data-baseweb="input"],
            section[data-testid="stSidebar"] [data-baseweb="select"] > div {
                min-height: 30px !important;
            }
            section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
                min-height: 30px !important;
                font-size: 0.8rem !important;
            }
            section[data-testid="stSidebar"] .sidebar-title {
                font-size: 0.8rem;
                margin: 0.04rem 0 0;
            }
            section[data-testid="stSidebar"] .sidebar-chip {
                min-height: 24px;
                padding: 0.14rem 0.5rem;
                font-size: 0.76rem;
            }
            .powered-list .sidebar-chip { font-size: 0.72rem; }
            .chip-icon, .agent-num { width: 18px; height: 18px; font-size: 0.66rem; }
            section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
                padding: 0.28rem 0.55rem !important;
                font-size: 0.78rem !important;
                min-height: 30px !important;
            }
            .brand-name { font-size: 0.9rem; }
        }


        .card-tile:not(.logo-tile) {
            position: relative;
            height: 102px;
        }
        .card-tile:not(.logo-tile) img {
            height: 102px;
            object-fit: cover;
            object-position: center 32%;
        }
        .card-tile:not(.logo-tile) .card-tile-body {
            position: absolute;
            left: 0;
            right: 0;
            bottom: 0;
            padding: 1.1rem 0.7rem 0.45rem;
            background: linear-gradient(180deg, rgba(15,23,42,0) 0%, rgba(15,23,42,0.72) 100%);
            color: #FFFFFF;
            font-size: 0.86rem;
        }
        .card-tile:not(.logo-tile) .card-tile-body b { color: #FFFFFF; }

        .card-tile.logo-tile {
            flex-direction: row;
            align-items: center;
            gap: 0.75rem;
            min-height: 64px;
            padding: 0.45rem 0.75rem;
            box-sizing: border-box;
        }
        .card-tile.logo-tile img {
            width: 92px;
            height: 50px;
            flex: none;
            object-fit: contain;
            padding: 3px 6px;
            box-sizing: border-box;
            background: #F8FAFC;
            border: 1px solid #EEF2F7;
            border-radius: 8px;
        }
        .card-tile.logo-tile .card-tile-body {
            padding: 0;
            font-size: 0.86rem;
            line-height: 1.3;
        }
        .card-tile.logo-tile .card-tile-sub { font-size: 0.74rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _brand_logo_html() -> str:
    for name in ("logo.png", "logo.jpg", "logo.jpeg"):
        uri = _img_to_data_uri(name)
        if uri:
            return (
                f'<img src="{uri}" style="width:32px;height:32px;border-radius:50%;'
                f'object-fit:cover;border:1px solid #CBD5E1;" alt="Logo"/>'
            )
    return "🧭"


@st.cache_resource(show_spinner=False)
def get_graph():
    return build_graph()


def _format_ordered_thread_id(seq: int, stamp: str | None = None) -> str:
    date_part = stamp or datetime.now().strftime("%Y%m%d")
    return f"PKT-{date_part}-{seq:03d}"


def _extract_seq(thread_id: str) -> int:
    match = re.search(r"(\d+)$", (thread_id or "").strip())
    return int(match.group(1)) if match else 0


def _load_thread_ids_from_db() -> list[str]:
    db_path = Path(config.CHECKPOINT_DB_PATH)
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            rows = conn.execute("SELECT DISTINCT thread_id FROM checkpoints").fetchall()
    except sqlite3.Error:
        return []
    return sorted(r[0] for r in rows if r[0] and r[0].startswith("PKT-"))


def _thread_has_checkpoint(thread_id: str) -> bool:
    db_path = Path(config.CHECKPOINT_DB_PATH)
    if not db_path.exists():
        return False
    try:
        with sqlite3.connect(db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM checkpoints WHERE thread_id = ? LIMIT 1", (thread_id,)
            ).fetchone()
    except sqlite3.Error:
        return False
    return row is not None


def _activate_thread(thread_id: str) -> None:
    st.session_state["thread_id_input"] = thread_id
    st.session_state["thread_selector"] = thread_id
    st.session_state["query_input"] = ""
    st.session_state["chat_reply"] = ""
    st.session_state["animate_plan"] = False
    cfg = {"configurable": {"thread_id": thread_id}}
    st.session_state["thread_config"] = cfg
    graph = get_graph()
    snapshot = graph.get_state(cfg)
    if snapshot and snapshot.values:
        st.session_state["last_result"] = snapshot.values
        st.session_state["pending_interrupt"] = get_pending_interrupt(graph, cfg)
    else:
        st.session_state["last_result"] = None
        st.session_state["pending_interrupt"] = None


def _next_thread_id(history: list[str]) -> str:
    stamp = datetime.now().strftime("%Y%m%d")
    prefix = f"PKT-{stamp}-"
    seqs = [_extract_seq(t) for t in history if t.startswith(prefix)]
    return _format_ordered_thread_id(max(seqs, default=0) + 1, stamp)


def _on_thread_pick() -> None:
    picked = st.session_state.get("thread_selector")
    if picked and picked != st.session_state.get("thread_id_input"):
        _activate_thread(picked)


def init_session_state() -> None:
    defaults = {
        "pending_interrupt": None,
        "last_result": None,
        "thread_config": None,
        "user_id_input": "haqdad_demo",
        "origin_input": "Lahore",
        "destination_input": "Multan",
        "travel_day_input": "Friday",
        "nights_input": 2,
        "passengers_input": 2,
        "slot_input": "morning",
        "query_input": "",
        "animate_plan": False,
        "pending_generate": False,
        "pending_generate_prompt": "",
        "pending_generate_thread": None,
        "auto_saved_paths": {},
        "chat_reply": "",
        "user_name": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if "thread_id_input" not in st.session_state:
        history = _load_thread_ids_from_db()
        if not history:
            history = [_format_ordered_thread_id(1)]
        st.session_state["thread_history"] = history
        _activate_thread(history[-1])


_AGENT_LABELS = {
    "weather_agent": "Weather Agent",
    "bus_agent": "Bus Agent",
    "hotel_agent": "Hotel Agent",
    "itinerary_agent": "Itinerary Agent",
    "booking_prep": "Final Coordinator",
    "finish": "Finish",
}


def _node_line(node: str, update: dict) -> str | None:
    update = update or {}
    if node == "supervisor":
        nxt = update.get("next_agent")
        return f"Supervisor \u2192 {_AGENT_LABELS.get(nxt, nxt)}" if nxt else None
    if node == "weather_agent":
        if update.get("weather_alert"):
            return "Weather Agent: rain alert found, your approval is needed"
        return f"Weather Agent: weather is clear, slot set to {update.get('selected_slot')}"
    if node == "weather_approval":
        if update.get("user_override"):
            return f"Weather approval: rain slot kept ({update.get('selected_slot')})"
        return f"Weather approval: switched to {update.get('selected_slot')} slot"
    if node == "bus_agent":
        results = update.get("bus_results") or []
        slot = results[0].get("slot") if results else ""
        return f"Bus Agent: {len(results)} buses found for the {slot} slot"
    if node == "bus_selection":
        bus = update.get("selected_bus") or {}
        if bus:
            return (f"Bus selected: {bus.get('operator')} ({bus.get('bus_class')}), "
                    f"departs {bus.get('departure_time')}")
        return "Bus selection: no valid bus chosen, asking again"
    if node == "hotel_agent":
        return f"Hotel Agent: {len(update.get('hotel_results') or [])} hotels found"
    if node == "hotel_selection":
        hotel = update.get("selected_hotel") or {}
        if hotel:
            return f"Hotel selected: {hotel.get('name')}"
        return "Hotel selection: no valid hotel chosen, asking again"
    if node == "itinerary_agent":
        return "Itinerary Agent: day-by-day plan is ready"
    if node == "booking_prep":
        booking = update.get("proposed_booking") or {}
        if booking:
            return f"Final Coordinator: grand total {booking.get('grand_total_display')}"
        return None
    if node == "human_approval":
        return f"Booking approval: {update.get('approval_status')}"
    if node == "execute_booking":
        confirmation = update.get("booking_confirmation") or {}
        if confirmation.get("booking_id"):
            return f"Booking confirmed: {confirmation['booking_id']}"
        return "Booking was not confirmed"
    if node == "finalize_response":
        return "Final Coordinator: final response is ready"
    return None


def run_graph(graph, payload, cfg) -> None:
    lines: list[str] = []
    placeholder = st.empty()

    def show_lines() -> None:
        rows = "".join(f"<div>{html.escape(line)}</div>" for line in lines)
        placeholder.markdown(f'<div class="run-log">{rows}</div>', unsafe_allow_html=True)

    for chunk in graph.stream(payload, config=cfg, stream_mode="updates"):
        for node, update in (chunk or {}).items():
            if node == "__interrupt__":
                continue
            line = _node_line(node, update if isinstance(update, dict) else {})
            if line and (not lines or lines[-1] != line):
                lines.append(line)
                show_lines()
                time.sleep(0.45)

    snapshot = graph.get_state(cfg)
    st.session_state.last_result = snapshot.values if snapshot else None
    st.session_state.pending_interrupt = get_pending_interrupt(graph, cfg)

    result = st.session_state.last_result or {}
    if result.get("final_response") and not st.session_state.pending_interrupt:
        st.session_state["animate_plan"] = True

    if lines:
        time.sleep(0.7)


def _start_new_thread() -> None:
    history = sorted(
        set(st.session_state.get("thread_history", [])) | set(_load_thread_ids_from_db())
    )
    current = st.session_state.get("thread_id_input", "")
    stamp = datetime.now().strftime("%Y%m%d")

    if current.startswith(f"PKT-{stamp}-") and not _thread_has_checkpoint(current):
        st.session_state["thread_history"] = sorted(set(history + [current]))
        _activate_thread(current)
        return

    next_id = _next_thread_id(history)
    st.session_state["thread_history"] = sorted(set(history + [next_id]))
    _activate_thread(next_id)


def _reset_trip_defaults() -> None:
    st.session_state["origin_input"] = "Lahore"
    st.session_state["destination_input"] = "Multan"
    st.session_state["travel_day_input"] = "Friday"
    st.session_state["nights_input"] = 2
    st.session_state["passengers_input"] = 2
    st.session_state["slot_input"] = "morning"


def _apply_prompt_to_fields(prompt: str) -> None:
    _reset_trip_defaults()
    lowered = prompt.lower()
    st.session_state["query_input"] = prompt

    found_cities = []
    for city in config.CITIES:
        idx = lowered.find(city.lower())
        if idx >= 0:
            found_cities.append((idx, city))
    cities = []
    for _, city in sorted(found_cities):
        if city not in cities:
            cities.append(city)
    if len(cities) >= 2:
        st.session_state["origin_input"] = cities[0]
        st.session_state["destination_input"] = cities[1]
    elif len(cities) == 1:
        st.session_state["destination_input"] = cities[0]
        st.session_state["origin_input"] = (
            "Multan" if cities[0] == "Lahore" else "Lahore"
        )

    for day in config.WEEKDAYS:
        if re.search(rf"\b{day.lower()}\b", lowered):
            st.session_state["travel_day_input"] = day
            break

    for slot, words in [
        ("morning", ("morning", "subah")),
        ("afternoon", ("afternoon", "dopahar", "dopehar")),
        ("night", ("night", "raat")),
    ]:
        if any(re.search(rf"\b{word}\b", lowered) for word in words):
            st.session_state["slot_input"] = slot
            break

    nights_match = re.search(r"(\d+)\s*(?:nights?|raaten|ratein)\b", lowered)
    if nights_match:
        st.session_state["nights_input"] = max(1, min(14, int(nights_match.group(1))))

    pax_match = re.search(
        r"(\d+)\s*(?:passengers?|banday|bande|log|people|persons?)\b", lowered
    )
    if pax_match:
        st.session_state["passengers_input"] = max(1, min(10, int(pax_match.group(1))))


_UNSUPPORTED_PLACES = [
    "karachi", "dubai", "japan", "paris", "bali", "peshawar", "quetta",
    "rawalpindi", "hyderabad", "gujranwala", "sialkot", "bahawalpur",
    "sargodha", "sukkur", "larkana", "abbottabad", "murree", "skardu",
    "gilgit", "hunza", "swat", "naran", "kaghan", "london", "new york",
]


def _unsupported_place(prompt: str) -> str | None:
    text = re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", prompt.lower())).strip()
    for place in _UNSUPPORTED_PLACES:
        if re.search(rf"\b{re.escape(place)}\b", text):
            return place.title()
    return None


def _on_preset_click(prompt: str) -> None:
    st.session_state["query_input"] = prompt
    st.session_state["chat_reply"] = ""
    st.session_state["pending_generate"] = False


def _extract_user_name(prompt: str) -> str | None:
    text = re.sub(r"[^a-z0-9 ]+", " ", prompt.lower())
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None

    candidate = None
    for pattern in (
        r"\bmera naam (.+)",
        r"\bmy name is (.+)",
        r"\bmain (.+?) (?:hun|hoon)\b",
        r"\bi am (.+)",
        r"\bi m (.+)",
        r"^(?:hi|hello|hey|salam) ([a-z]+(?: [a-z]+)?)$",
    ):
        match = re.search(pattern, text)
        if match:
            candidate = match.group(1)
            break
    if not candidate:
        return None

    stop_words = {
        "hai", "hun", "hoon", "and", "aur", "kya", "bhool", "jao",
        "going", "planning", "looking", "from", "in", "at", "a", "an",
        "the", "here", "back", "fine", "good", "ok", "happy", "theek",
        "dost", "bhai", "sir", "madam", "morning", "afternoon", "night",
        "subah", "dopahar", "raat", "trip", "travel", "plan", "bus",
        "hotel", "jana", "jaana", "safar", "booking", "ticket",
    }
    stop_words.update(city.lower() for city in config.CITIES)
    stop_words.update(day.lower() for day in config.WEEKDAYS)

    words = []
    for word in candidate.split():
        if word in stop_words or not word.isalpha():
            break
        words.append(word)
        if len(words) == 3:
            break
    if not words:
        return None
    return " ".join(word.title() for word in words)


def _chat_reply_for_prompt(
    prompt: str, user_name: str = "", name_just_saved: bool = False
) -> str | None:
    text = re.sub(r"[^a-z0-9 ]+", " ", prompt.lower())
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None

    unsupported = _unsupported_place(prompt)
    if unsupported:
        return (
            f"{unsupported} is not available. Plans are only available between "
            "Lahore, Multan, Faisalabad and Islamabad. "
            "Choose a preset or type, for example: Lahore to Multan."
        )

    trip_words = (
        [city.lower() for city in config.CITIES]
        + [day.lower() for day in config.WEEKDAYS]
        + [
            "morning", "afternoon", "night", "subah", "dopahar", "dopehar",
            "raat", "trip", "travel", "plan", "booking", "book", "bus",
            "hotel", "itinerary", "safar", "jana", "jaana", "nights",
            "passengers", "passenger", "banday", "bande",
            "ticket", "route", "departure", "stay", "visit", "ghumna",
            "ghoomna", "tour",
        ]
    )
    if any(re.search(rf"\b{re.escape(word)}\b", text) for word in trip_words):
        return None

    example = (
        "Choose a preset or type, for example: Lahore to Multan. "
        "To change the details, also include the day, slot and nights."
    )
    name_part = f" {user_name}" if user_name else ""
    if text in ("mera naam kya hai", "mera naam batao", "what is my name"):
        if user_name:
            return f"Your name is {user_name}. " + example
        return "You have not told me your name yet. Type: my name is ... . " + example
    if name_just_saved and user_name:
        if text.startswith(("salam", "assalam", "aoa")):
            return (
                f"Wa alaikum assalam {user_name}! "
                "Where would you like to plan a trip to? " + example
            )
        return (
            f"Hi {user_name}! "
            "Where would you like to plan a trip to? " + example
        )
    if text in ("salam", "assalam o alaikum", "assalamualaikum", "aoa") or text.startswith("assalam"):
        return f"Wa alaikum assalam{name_part}! Where would you like to plan a trip to? " + example
    if text in ("hi", "hello", "hey", "hii", "hiii", "good morning", "good afternoon", "good evening"):
        return f"Hi{name_part}! Where would you like to plan a trip to? " + example
    if text in ("thanks", "thank you", "shukriya", "ok", "okay", "theek hai", "theek", "bye", "allah hafiz"):
        return f"You are welcome{name_part}! Let me know if you would like to plan another trip. " + example
    if text in ("how are you", "kaisay ho", "kaise ho", "kya haal hai", "kya hal hai"):
        return f"I am doing well{name_part}, thank you. Where would you like to plan a trip to? " + example
    if text in ("help", "madad", "who are you", "tum kaun ho", "tum kya karte ho", "kya kar sakte ho"):
        return (
            "I plan weather, bus, hotel and itinerary details between "
            "Lahore, Multan, Faisalabad and Islamabad. " + example
        )
    if user_name:
        return (
            f"{user_name}, that did not look like a trip request, so I did "
            "not start a plan. " + example
        )
    return (
        "That did not look like a trip request, so I did not start a plan. "
        + example
    )


def _on_generate_click() -> None:
    prompt = str(st.session_state.get("query_input") or "").strip()
    if not prompt:
        st.session_state["chat_reply"] = (
            "First choose a preset or describe your trip, then press Generate."
        )
        st.session_state["pending_generate"] = False
        return
    normalized = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", prompt.lower())).strip()
    if normalized in ("mera naam bhool jao", "forget my name", "naam bhool jao"):
        st.session_state["user_name"] = ""
        st.session_state["chat_reply"] = (
            "Okay, I have forgotten your name. To tell me again, "
            "type: my name is ..."
        )
        st.session_state["pending_generate"] = False
        st.session_state["query_input"] = ""
        return
    extracted_name = _extract_user_name(prompt) if prompt else None
    name_just_saved = False
    if extracted_name:
        st.session_state["user_name"] = extracted_name
        name_just_saved = True
    chat_reply = (
        _chat_reply_for_prompt(
            prompt,
            user_name=st.session_state.get("user_name", ""),
            name_just_saved=name_just_saved,
        )
        if prompt
        else None
    )
    if chat_reply:
        st.session_state["chat_reply"] = chat_reply
        st.session_state["pending_generate"] = False
        st.session_state["query_input"] = ""
        return
    st.session_state["chat_reply"] = ""
    if prompt:
        _apply_prompt_to_fields(prompt)
    st.session_state["pending_generate"] = True
    st.session_state["pending_generate_prompt"] = prompt
    st.session_state["pending_generate_thread"] = st.session_state["thread_id_input"]


def _generate_trip(user_id, thread_id, user_query: str) -> None:
    if _thread_has_checkpoint(thread_id):
        st.warning(
            "This thread has already been used. Press New Thread in the "
            "sidebar, then press Generate. You can select the old thread "
            "from Ordered Threads to view it again."
        )
        return

    graph = get_graph()
    cfg = {"configurable": {"thread_id": thread_id}}
    st.session_state.thread_config = cfg
    state = make_initial_state(
        user_id=user_id,
        thread_id=thread_id,
        origin=st.session_state["origin_input"],
        destination=st.session_state["destination_input"],
        travel_day=st.session_state["travel_day_input"],
        nights=int(st.session_state["nights_input"]),
        passengers=int(st.session_state["passengers_input"]),
        preferred_slot=st.session_state["slot_input"],
        user_query=user_query,
    )
    run_graph(graph, state, cfg)
    st.rerun()


def _process_pending_generate(user_id) -> None:
    if not st.session_state.get("pending_generate"):
        return
    prompt = st.session_state.get("pending_generate_prompt", "")
    thread_id = (
        st.session_state.get("pending_generate_thread")
        or st.session_state["thread_id_input"]
    )
    st.session_state["pending_generate"] = False
    if prompt:
        st.markdown(
            f'<div class="user-prompt-line">{html.escape(prompt)}</div>',
            unsafe_allow_html=True,
        )
    _generate_trip(user_id, thread_id, prompt)


def _active_pipeline_index() -> int | None:
    interrupt = st.session_state.pending_interrupt
    if interrupt:
        return {
            "weather_approval": 1,
            "bus_selection": 2,
            "hotel_selection": 3,
            "booking_approval": 5,
        }.get(interrupt.get("type"))
    values = st.session_state.last_result or {}
    return {
        "weather_agent": 1,
        "bus_agent": 2,
        "hotel_agent": 3,
        "itinerary_agent": 4,
        "booking_prep": 5,
        "finish": 5,
    }.get(values.get("next_agent"))


def render_sidebar():
    with st.sidebar:
        st.markdown(
            f"<div class='brand-row'>{_brand_logo_html()}"
            "<div><div class='brand-name'>PK Travel Studio</div>"
            "<div class='brand-sub'>AI Pakistan Travel Booking</div></div></div>",
            unsafe_allow_html=True,
        )
        st.divider()

        user_id = st.text_input("👤 User ID", key="user_id_input")

        history = sorted(
            set(st.session_state.get("thread_history", []))
            | set(_load_thread_ids_from_db())
            | {st.session_state["thread_id_input"]}
        )
        st.session_state["thread_history"] = history

        st.selectbox(
            "🧵 Ordered Threads",
            options=history,
            key="thread_selector",
            on_change=_on_thread_pick,
        )

        st.markdown("<div class='sidebar-title'>📌 Current Thread ID</div>", unsafe_allow_html=True)
        st.markdown(
            f"<div class='sidebar-chip thread-id-chip'>🔖 {st.session_state['thread_id_input']}</div>",
            unsafe_allow_html=True,
        )
        thread_id = st.session_state["thread_id_input"]

    
        btn_cols = st.columns(2, gap="small")
        with btn_cols[0]:
            st.button(
                "➕ New Thread",
                type="secondary",
                use_container_width=True,
                on_click=_start_new_thread,
            )
        with btn_cols[1]:
            st.button(
                "↻ Reload",
                type="primary",
                use_container_width=True,
                on_click=lambda: _activate_thread(st.session_state["thread_id_input"]),
            )

      
        env_key = os.getenv("GROQ_API_KEY", "")
        key_label = "🔑 GROQ Key · received" if env_key else "🔑 GROQ Key · not received"
        with st.expander(key_label, expanded=False):
            groq_key_input = st.text_input("GROQ_API_KEY", value=env_key, type="password")
            if groq_key_input:
                os.environ["GROQ_API_KEY"] = groq_key_input
                config.GROQ_API_KEY = groq_key_input
                st.markdown(
                    f"<div class='key-ok'>● Key received · Model: {config.GROQ_MODEL}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    "<div class='key-missing'>● Key not received · check your .env file</div>",
                    unsafe_allow_html=True,
                )

        st.markdown("<div class='sidebar-title'>Powered by</div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='powered-list'>"
            "<div class='sidebar-chip'><span class='chip-icon icon-blue'>🔗</span>LangGraph</div>"
            f"<div class='sidebar-chip' title='{config.GROQ_MODEL}'>"
            "<span class='chip-icon icon-orange'>⚡</span>Groq</div>"
            "<div class='sidebar-chip' title='SQLite Checkpoints'><span class='chip-icon icon-teal'>🗄</span>SQLite</div>"
            "<div class='sidebar-chip' title='Human-in-the-Loop'><span class='chip-icon icon-purple'>🙋</span>HITL</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        st.markdown("<div class='sidebar-title'>Agent Pipeline</div>", unsafe_allow_html=True)
        active_idx = _active_pipeline_index()
        for num, name, icon, color in [
            (1, "Weather Agent", "🌦", "num-sky"),
            (2, "Bus Agent", "🚌", "num-orange"),
            (3, "Hotel Agent", "🏨", "num-purple"),
            (4, "Itinerary Agent", "🗺", "num-green"),
            (5, "Final Coordinator", "🎯", "num-coral"),
        ]:
            cls = "sidebar-chip active" if active_idx == num else "sidebar-chip"
            marker = "▶" if active_idx == num else icon
            st.markdown(
                f"<div class='{cls}'><span class='agent-num {color}'>{num}</span>"
                f"<span class='agent-name'>{name}</span><span>{marker}</span></div>",
                unsafe_allow_html=True,
            )

        with st.expander("🗄 SQLite Checkpoint State", expanded=False):
            cfg = {"configurable": {"thread_id": thread_id}}
            try:
                snapshot = get_graph().get_state(cfg)
                values = snapshot.values or {}
                st.json(
                    {
                        "thread_id": thread_id,
                        "step_count": values.get("step_count"),
                        "next_agent": values.get("next_agent"),
                        "selected_slot": values.get("selected_slot"),
                        "weather_alert": values.get("weather_alert", False),
                        "user_override": values.get("user_override", False),
                        "approval_status": values.get("approval_status"),
                        "groq_model": config.GROQ_MODEL,
                        "checkpoint_db": str(config.CHECKPOINT_DB_PATH),
                    }
                )
            except Exception as e:
                st.write(f"No checkpoint state yet ({e}).")

    return user_id, thread_id


def render_trip_form(user_id, thread_id):
    st.markdown(
        """
        <div class="hero-box">
            <div class="hero-badge">PAK AI · Multi-Agent System</div>
            <div class="hero-title">AI Pakistan Intercity Travel Booking System</div>
            <div class="hero-sub">Weather, bus, hotel, and itinerary agents coordinated with 4 HITL approvals.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_cols = st.columns(4, gap="small")
    for col, (label, img_file) in zip(
        c_cols,
        [
            ("Lahore (LHE)", "lahore.jpg"),
            ("Multan (MUX)", "multan.jpg"),
            ("Faisalabad (LYP)", "faisalabad.jpg"),
            ("Islamabad (ISB)", "islamabad.jpg"),
        ],
    ):
        uri = _img_to_data_uri(img_file)
        img_html = f'<img src="{uri}" alt="{label}"/>' if uri else ""
        with col:
            st.markdown(
                f'<div class="card-tile">{img_html}<div class="card-tile-body"><b>{label}</b></div></div>',
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:3px'></div>", unsafe_allow_html=True)
    b_cols = st.columns(3, gap="small")
    for col, (name, sub, img_file) in zip(
        b_cols,
        [
            ("Daewoo Express", "Executive · 4.8★", "daewoo_bus.jpg"),
            ("Faisal Movers", "Business · 4.7★", "faisal_movers_bus.jpg"),
            ("Silk Line", "Standard · 4.2★", "silk_line_bus.jpg"),
        ],
    ):
        uri = _img_to_data_uri(img_file)
        img_html = f'<img src="{uri}" alt="{name}"/>' if uri else ""
        with col:
            st.markdown(
                f'<div class="card-tile logo-tile">{img_html}'
                f'<div class="card-tile-body"><b>{name}</b><div class="card-tile-sub">{sub}</div></div></div>',
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:3px'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            "<div class='describe-label'>Describe your trip</div>",
            unsafe_allow_html=True,
        )
        preset_cols = st.columns(4, gap="small")
        for col, (label, prompt_text) in zip(
            preset_cols,
            [
                ("Lahore → Multan", "Lahore to Multan"),
                ("Multan → Islamabad", "Multan to Islamabad"),
                ("Faisalabad → Lahore", "Faisalabad to Lahore"),
                ("Islamabad → Faisalabad", "Islamabad to Faisalabad"),
            ],
        ):
            with col:
                st.button(
                    label,
                    key="preset_" + prompt_text.lower().replace(" ", "_"),
                    type="secondary",
                    use_container_width=True,
                    on_click=_on_preset_click,
                    args=(prompt_text,),
                )

        st.text_area(
            "Trip prompt",
            key="query_input",
            height=56,
            label_visibility="collapsed",
            placeholder=(
                "Enter your own trip, for example, Lahore to Multan, or... "
                "Thursday night Multan to Islamabad, 3 nights, 1 passenger"
            ),
        )
        st.button(
            "\U0001f680 Generate My Travel Plan",
            type="primary",
            use_container_width=True,
            on_click=_on_generate_click,
        )
        if st.session_state.get("chat_reply"):
            st.info(st.session_state["chat_reply"])
        else:
            st.markdown(
                '<div class="prompt-hint">Choose a preset or enter your own trip.'
                "If you don't specify the day, time slot, or number of nights, the defaults will be Friday morning and 2 nights, "
                "2 passengers will work..</div>",
                unsafe_allow_html=True,
            )


def render_weather_pause(graph, cfg, payload):
    st.warning(f"PAUSE #1 — Weather Rain Alert: {payload['message']}")
    with st.expander("Weather details for the day"):
        st.json(payload["weather_slots"])
    col1, col2 = st.columns(2)
    with col1:
        if st.button(f"Switch to {payload['suggested_slot']}", type="primary", use_container_width=True):
            run_graph(graph, Command(resume="switch"), cfg)
            st.rerun()
    with col2:
        if st.button(f"Keep {payload['preferred_slot']} (Rain Risk)", type="secondary", use_container_width=True):
            run_graph(graph, Command(resume="keep"), cfg)
            st.rerun()


def render_bus_selection_pause(graph, cfg, payload):
    st.info(payload["message"])
    options = payload.get("options") or []
    if not options:
        st.error("No buses available for this route/slot.")
        return
    labels = [
        f"{b['operator']} ({b['bus_class']}) {b.get('rating', '')}\u2605 — {b['slot']} "
        f"{b['departure_time']} \u2192 {b['arrival_time']}"
        f"{' (+1 day)' if b.get('arrival_next_day') else ''} — "
        f"{tools.format_pkr(b['fare_pkr'])} — {b['seats_available']} seats left"
        for b in options
    ]
    choice_idx = st.radio(
        "Choose a bus:", range(len(options)), format_func=lambda i: labels[i],
        key=f"bus_choice_{cfg['configurable']['thread_id']}",
    )
    if st.button("Confirm Bus Selection", type="primary"):
        run_graph(graph, Command(resume=options[choice_idx]["bus_id"]), cfg)
        st.rerun()


def render_hotel_selection_pause(graph, cfg, payload):
    st.info(payload["message"])
    options = payload.get("options") or []
    if not options:
        st.error("No hotels available for this destination.")
        return
    labels = [
        f"{h['name']} — {h.get('rating', 'N/A')}\u2605 — "
        f"{tools.format_pkr(h['price_per_night_pkr'])}/night \u00d7 {h.get('rooms', 1)} room(s) — "
        f"Total: {tools.format_pkr(h['total_cost_pkr'])}"
        for h in options
    ]
    choice_idx = st.radio(
        "Choose a hotel:", range(len(options)), format_func=lambda i: labels[i],
        key=f"hotel_choice_{cfg['configurable']['thread_id']}",
    )
    if st.button("Confirm Hotel Selection", type="primary"):
        run_graph(graph, Command(resume=options[choice_idx]["hotel_id"]), cfg)
        st.rerun()


def render_booking_approval_pause(graph, cfg, payload):
    booking = payload["proposed_booking"]
    st.info(payload["message"])
    st.markdown("### Proposed Booking")
    st.write(f"**Route:** {booking['origin']} → {booking['destination']} ({booking['travel_day']})")
    st.write(
        f"**Slot:** {booking['selected_slot']} | **Passengers:** {booking['passengers']} | "
        f"**Nights:** {booking['nights']}"
    )
    st.write(f"**Bus:** {booking['bus']['operator']} ({booking['bus']['bus_class']}) — {tools.format_pkr(booking['bus_total_pkr'])}")
    st.write(
        f"**Hotel:** {booking['hotel']['name']} "
        f"({booking['hotel'].get('rooms', 1)} room(s)) — {tools.format_pkr(booking['hotel_total_pkr'])}"
    )
    st.write(f"**Grand Total:** {booking['grand_total_display']}")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Approve Booking", type="primary", use_container_width=True):
            run_graph(graph, Command(resume="approve"), cfg)
            st.rerun()
    with col2:
        if st.button("Reject Booking", type="secondary", use_container_width=True):
            run_graph(graph, Command(resume="reject"), cfg)
            st.rerun()


def render_pending_interrupt(graph, cfg, payload):
    itype = payload.get("type")
    st.subheader("Action Needed")
    result = st.session_state.get("last_result") or {}
    if result.get("origin") and result.get("destination"):
        st.markdown(
            "<div class='trip-summary-line'>"
            f"{result['origin']} → {result['destination']} · "
            f"{result.get('travel_day', '')} {result.get('preferred_slot', '')} · "
            f"{result.get('nights', '')} nights · "
            f"{result.get('passengers', '')} passengers</div>",
            unsafe_allow_html=True,
        )
    handlers = {
        "weather_approval": render_weather_pause,
        "bus_selection": render_bus_selection_pause,
        "hotel_selection": render_hotel_selection_pause,
        "booking_approval": render_booking_approval_pause,
    }
    handler = handlers.get(itype)
    if handler:
        handler(graph, cfg, payload)
    else:
        st.error(f"Unknown pause type: {itype}")


def _build_plan_markdown(result: dict) -> str:
    booking = result.get("proposed_booking") or {}
    confirmation = result.get("booking_confirmation") or {}
    bus = booking.get("bus", {})
    hotel = booking.get("hotel", {})
    plan_text = result.get("itinerary_plan") or result.get("final_response") or ""
    arrival = f"{bus.get('destination_terminal')} @ {bus.get('arrival_time')}"
    if bus.get("arrival_next_day"):
        arrival += " (+1 day)"
    lines = [
        "# AI Pakistan Intercity Travel Plan",
        "",
        f"- Booking ID: {confirmation.get('booking_id', 'N/A')}",
        f"- Status: {confirmation.get('status', 'N/A')}",
        f"- Route: {booking.get('origin')} -> {booking.get('destination')}",
        f"- Day / Slot: {booking.get('travel_day')} ({booking.get('selected_slot')})",
        f"- Passengers: {booking.get('passengers')} | Nights: {booking.get('nights')}",
        "",
        "## Bus Ticket",
        f"- Operator: {bus.get('operator')} ({bus.get('bus_class')})",
        f"- Departure: {bus.get('origin_terminal')} @ {bus.get('departure_time')}",
        f"- Arrival: {arrival}",
        f"- Bus Fare: {tools.format_pkr(booking.get('bus_total_pkr', 0))}",
        "",
        "## Hotel Voucher",
        f"- Hotel: {hotel.get('name')} ({hotel.get('rating', 'N/A')}*)",
        f"- Rooms: {hotel.get('rooms', 1)}",
        f"- Stay Total: {tools.format_pkr(booking.get('hotel_total_pkr', 0))}",
        "",
        f"## Grand Total: {booking.get('grand_total_display')}",
        "",
        "## Travel Plan",
        "",
        plan_text,
        "",
    ]
    return "\n".join(lines)


def _auto_save_plan(result: dict) -> str:
    confirmation = result.get("booking_confirmation") or {}
    if confirmation.get("status") != "CONFIRMED":
        return ""
    booking_id = confirmation.get("booking_id") or result.get("thread_id") or "plan"
    folder = Path(__file__).parent / "travel_plans"
    folder.mkdir(parents=True, exist_ok=True)

    saved_paths = st.session_state.setdefault("auto_saved_paths", {})
    existing = saved_paths.get(booking_id)
    if existing and (Path(__file__).parent / existing).exists():
        return existing

    for path in sorted(folder.glob("travel_plan_*.md")):
        try:
            head = path.read_text(encoding="utf-8", errors="ignore")[:600]
        except OSError:
            continue
        if f"Booking ID: {booking_id}" in head:
            relative = f"travel_plans/{path.name}"
            saved_paths[booking_id] = relative
            return relative

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"travel_plan_{stamp}.md"
    path = folder / filename
    if path.exists():
        filename = f"travel_plan_{stamp}_{booking_id}.md"
        path = folder / filename
    path.write_text(_build_plan_markdown(result), encoding="utf-8")
    relative = f"travel_plans/{filename}"
    saved_paths[booking_id] = relative
    return relative


def render_final_result(result):
    confirmation = result.get("booking_confirmation") or {}
    if result.get("approval_status") == "rejected" or confirmation.get("status") != "CONFIRMED":
        st.session_state["animate_plan"] = False
        st.subheader("Booking Rejected / Cancelled")
        st.error("Booking was rejected / cancelled.")
        st.button(
            "Plan Another Trip", type="primary", use_container_width=True,
            on_click=_start_new_thread,
        )
        return

    st.subheader("Travel Plan & Booking Details")
    if result.get("user_override"):
        st.markdown(
            '<div class="override-banner">Rain Override Active: Kept original slot despite rain warning.</div>',
            unsafe_allow_html=True,
        )

    booking = result.get("proposed_booking") or {}
    bus = booking.get("bus", {})
    hotel = booking.get("hotel", {})
    confirmation = result.get("booking_confirmation") or {}

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.markdown(
            f"""
            <div class="ticket-card">
                <h4>Bus Ticket</h4>
                <div><b>{bus.get('operator', 'N/A')}</b> ({bus.get('bus_class', '')})</div>
                <div>{bus.get('origin_terminal', '')} {bus.get('departure_time', '')} → {bus.get('destination_terminal', '')} {bus.get('arrival_time', '')}{' (+1 day)' if bus.get('arrival_next_day') else ''}</div>
                <div>Fare: <b>{tools.format_pkr(booking.get('bus_total_pkr', 0))}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="ticket-card">
                <h4>Hotel Voucher</h4>
                <div><b>{hotel.get('name', 'N/A')}</b> ({hotel.get('rating', 'N/A')}★)</div>
                <div>{booking.get('nights', 0)} night(s) · {hotel.get('rooms', 1)} room(s) · {booking.get('passengers', 0)} passenger(s)</div>
                <div>Total: <b>{tools.format_pkr(booking.get('hotel_total_pkr', 0))}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("#### Travel Plan (Browser View)")
    plan_source = result.get("itinerary_source")
    if plan_source == "llm":
        st.caption(f"Plan by LLM · {config.GROQ_MODEL}")
    elif plan_source == "fallback":
        st.caption("Fallback plan · The LLM did not run.")
        if result.get("groq_error"):
            st.code(str(result["groq_error"]), language=None)
    else:
        st.caption("The previous plan is saved · Create a new one by starting a new thread")
    plan_text = result.get("itinerary_plan") or result.get("final_response") or ""
    if st.session_state.get("animate_plan"):
        plan_lines = plan_text.splitlines() or [plan_text]
        placeholder = st.empty()
        shown: list[str] = []
        delay = min(0.32, 4.5 / max(len(plan_lines), 1))
        for idx, line in enumerate(plan_lines):
            shown.append(line)
            cursor = " \u258c" if idx < len(plan_lines) - 1 else ""
            placeholder.markdown(
                f'<div class="plan-card">{html.escape(chr(10).join(shown))}{cursor}</div>',
                unsafe_allow_html=True,
            )
            time.sleep(delay)
        st.session_state["animate_plan"] = False
    else:
        st.markdown(f'<div class="plan-card">{html.escape(plan_text)}</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:3px'></div>", unsafe_allow_html=True)
    st.success(f"Booking confirmed \u2014 ID {confirmation.get('booking_id', 'N/A')}")

    saved_path = _auto_save_plan(result)
    a1, a2, a3 = st.columns([1, 1.9, 1], gap="small")
    with a1:
        st.download_button(
            "\u2b07 Download Plan",
            data=_build_plan_markdown(result),
            file_name=Path(saved_path).name,
            mime="text/markdown",
            use_container_width=True,
        )
    with a2:
        st.markdown(
            f'<div class="auto-saved-line" title="{html.escape(saved_path, quote=True)}">'
            f"\U0001f4c1 Auto-saved \u2192 {html.escape(saved_path)}</div>",
            unsafe_allow_html=True,
        )
    with a3:
        st.button(
            "Plan Another Trip", type="primary", use_container_width=True,
            on_click=_start_new_thread,
        )


def main():
    _inject_light_css()
    init_session_state()
    user_id, thread_id = render_sidebar()

    graph = get_graph()
    cfg = {"configurable": {"thread_id": thread_id}}

    if st.session_state.get("pending_generate"):
        _process_pending_generate(user_id)
    elif st.session_state.pending_interrupt:
        render_pending_interrupt(graph, cfg, st.session_state.pending_interrupt)
    elif st.session_state.last_result and st.session_state.last_result.get("final_response"):
        render_final_result(st.session_state.last_result)
    else:
        render_trip_form(user_id, thread_id)


if __name__ == "__main__":
    main()
