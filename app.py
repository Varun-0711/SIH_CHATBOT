import os
import json
import uuid
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from src.faq_store import FAQStore
from src.translation import TranslatorService, SUPPORTED_LANGUAGES
from src.retriever import Retriever
from src.context import ContextManager
from src.logger import SQLiteLogger
from src.gemini_provider import generate_with_gemini


APP_TITLE = "Multilingual Campus Chatbot (MVP)"
FALLBACK_CONTACT = "principal@srec.ac.in / +91 75300 89996"
FALLBACK_MESSAGE = f"I didn’t understand. Please rephrase or contact admin at {FALLBACK_CONTACT}."
MAX_CONTEXT_TURNS = 5
DATA_DIR = os.path.join(os.getcwd(), "data")
DEFAULT_FAQ_JSON = os.path.join(DATA_DIR, "faqs.json")
DEFAULT_FAQ_CSV = os.path.join(DATA_DIR, "faqs.csv")
LOG_DB_PATH = os.path.join(os.getcwd(), "logs", "chat_logs.sqlite")
MIN_CONFIDENCE = 0.25


GREETING_KEYWORDS = {
    "en": {"hi", "hello", "hey", "yo", "good morning", "good afternoon", "good evening"},
    "hi": {"hi", "hello", "namaste", "नमस्ते", "नमस्कार"},
    "te": {"hi", "hello", "namaste", "నమస్తే"},
    "ta": {"hi", "hello", "vanakkam", "வணக்கம்"},
}

SAFE_SMALL_TALK = {
    "en": "Hi! I can help with campus FAQs (fees, scholarships, timetable, holidays, contacts). What would you like to know?",
    "hi": "नमस्ते! मैं कैंपस से जुड़ी FAQs में मदद कर सकता/सकती हूँ (fees, scholarship, timetable, holidays, contacts)। आप क्या जानना चाहेंगे?",
    "te": "హలో! నేను క్యాంపస్ FAQలలో సహాయం చేయగలను (fees, scholarships, timetable, holidays, contacts). మీకు ఏం తెలుసుకోవాలి?",
    "ta": "வணக்கம்! கல்லூரி FAQ களில் உதவ முடியும் (fees, scholarships, timetable, holidays, contacts). என்ன தெரிந்து கொள்ள விரும்புகிறீர்கள்?",
}


def init_state():
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []  # list of dicts: {role, content, time}
    if "faq_store" not in st.session_state:
        st.session_state.faq_store = FAQStore()
    if "retriever" not in st.session_state:
        st.session_state.retriever = None
    if "translator" not in st.session_state:
        st.session_state.translator = TranslatorService()
    if "context_manager" not in st.session_state:
        st.session_state.context_manager = ContextManager(max_turns=MAX_CONTEXT_TURNS)
    if "logger" not in st.session_state:
        st.session_state.logger = SQLiteLogger(LOG_DB_PATH)
    if "debug" not in st.session_state:
        st.session_state.debug = False


def load_default_faqs():
    store: FAQStore = st.session_state.faq_store
    if os.path.exists(DEFAULT_FAQ_JSON):
        store.load_from_json(DEFAULT_FAQ_JSON)
    elif os.path.exists(DEFAULT_FAQ_CSV):
        store.load_from_csv(DEFAULT_FAQ_CSV)
    else:
        st.warning("No default FAQ file found in data/. Please upload one.")

    st.session_state.retriever = Retriever(store.get_all())


def sidebar_controls():
    st.sidebar.header("Settings")
    # Provider status
    provider = os.getenv("MODEL_PROVIDER", "retrieval").lower().strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    gemini_key_set = bool(os.getenv("GEMINI_API_KEY"))
    if provider == "gemini":
        st.sidebar.info(
            f"Provider: Gemini\n\nModel: {gemini_model}\n\nAPI key detected: {'Yes' if gemini_key_set else 'No'}"
        )
    else:
        st.sidebar.info("Provider: Retrieval (no LLM)")
    language_display = {
        "English": "en",
        "Hindi (हिंदी)": "hi",
        "Telugu (తెలుగు)": "te",
        "Tamil (தமிழ்)": "ta",
    }
    selected_label = st.sidebar.selectbox("Chat Language", list(language_display.keys()), index=0)
    selected_lang = language_display[selected_label]

    st.sidebar.checkbox("Debug mode (show top matches)", value=st.session_state.debug, key="debug")

    # Context size for Gemini grounding
    if "gemini_k" not in st.session_state:
        st.session_state.gemini_k = 3
    st.sidebar.slider("Gemini context size (top-k FAQs)", min_value=1, max_value=10, value=st.session_state.gemini_k, step=1, key="gemini_k")

    # Option to pass the entire CSV as context (capped for safety)
    if "gemini_full_csv" not in st.session_state:
        st.session_state.gemini_full_csv = False
    st.sidebar.checkbox("Use full CSV for Gemini (capped)", value=st.session_state.gemini_full_csv, key="gemini_full_csv")
    if "gemini_full_cap" not in st.session_state:
        st.session_state.gemini_full_cap = 200
    if st.session_state.gemini_full_csv:
        st.sidebar.number_input("Max rows to send (cap)", min_value=10, max_value=1000, value=st.session_state.gemini_full_cap, step=10, key="gemini_full_cap")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Update FAQs")
    uploaded = st.sidebar.file_uploader("Upload JSON or CSV", type=["json", "csv"], accept_multiple_files=False)
    if uploaded is not None:
        try:
            if uploaded.type == "application/json" or uploaded.name.lower().endswith(".json"):
                data = json.load(uploaded)
                st.session_state.faq_store.load_from_records(data)
                st.success("Loaded FAQs from uploaded JSON.")
            elif uploaded.type in ("text/csv", "application/vnd.ms-excel") or uploaded.name.lower().endswith(".csv"):
                df = pd.read_csv(uploaded)
                st.session_state.faq_store.load_from_dataframe(df)
                st.success("Loaded FAQs from uploaded CSV.")
            else:
                st.error("Unsupported file type.")
            st.session_state.retriever = Retriever(st.session_state.faq_store.get_all())
        except Exception as e:
            st.error(f"Failed to load uploaded FAQ file: {e}")

    st.sidebar.markdown("---")
    if st.sidebar.button("Clear chat"):
        st.session_state.messages = []
        st.session_state.context_manager.reset()

    return selected_lang


def is_greeting(text: str, lang: str) -> bool:
    tokens = text.lower().strip()
    keywords = GREETING_KEYWORDS.get(lang, GREETING_KEYWORDS["en"])
    return any(k in tokens for k in keywords)


def render_messages():
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])  # messages already translated for UI language


def answer_query(user_text: str, ui_lang: str) -> str:
    translator: TranslatorService = st.session_state.translator
    retriever: Retriever = st.session_state.retriever
    context_manager: ContextManager = st.session_state.context_manager

    provider = os.getenv("MODEL_PROVIDER", "retrieval").lower().strip()
    use_gemini = provider == "gemini"

    # Route greetings via Gemini too when enabled
    if is_greeting(user_text, ui_lang) and not use_gemini:
        return SAFE_SMALL_TALK.get(ui_lang, SAFE_SMALL_TALK["en"])

    # Translate user message to English for retrieval if needed
    query_en = translator.translate(user_text, source=ui_lang, target="en") if ui_lang != "en" else user_text

    # Combine with brief context (last few user messages only)
    context_text = context_manager.build_context_text()
    if context_text:
        query_en = f"{context_text}\nCurrent question: {query_en}"

    # Retrieve
    candidate, score = retriever.retrieve_best(query_en)

    if use_gemini:
        # Determine context set
        context_chunks = []
        if bool(st.session_state.get("gemini_full_csv", False)):
            all_faqs = st.session_state.faq_store.get_all()
            cap = int(st.session_state.get("gemini_full_cap", 200))
            context_chunks = all_faqs[:cap]
        else:
            # Use top-k retrieved entries
            k = max(1, int(st.session_state.get("gemini_k", 3)))
            faqs, scores = retriever.retrieve_top_k(query_en, k=k)
            context_chunks = faqs
        try:
            response_en = generate_with_gemini(
                prompt=query_en,
                context_chunks=context_chunks,
                fallback_contact=FALLBACK_CONTACT,
            )
            if not response_en:
                response_en = FALLBACK_MESSAGE
        except Exception as e:
            response_en = FALLBACK_MESSAGE
            if st.session_state.debug:
                st.warning(f"Gemini error: {e}")
    else:
        if candidate is None or score < MIN_CONFIDENCE:
            response_en = FALLBACK_MESSAGE
        else:
            response_en = candidate["answer"]

    # Translate response back to UI language if needed
    response_ui = translator.translate(response_en, source="en", target=ui_lang) if ui_lang != "en" else response_en

    # Debug panel
    if st.session_state.debug:
        with st.expander("Debug: top matches"):
            faqs, scores = retriever.retrieve_top_k(query_en, k=3)
            for i, (f, s) in enumerate(zip(faqs, scores), start=1):
                st.write({"rank": i, "score": round(float(s), 3), "question": f.get("question", "")})
        if os.getenv("MODEL_PROVIDER", "retrieval").lower().strip() == "gemini":
            with st.expander("Debug: Gemini context preview"):
                preview = context_chunks if 'context_chunks' in locals() else []
                st.write({"num_chunks": len(preview)})
                for i, ch in enumerate(preview[:5], start=1):
                    st.code(f"Q: {ch.get('question','')}\nA: {ch.get('answer','')[:500]}...", language=None)

    return response_ui


def main():
    st.set_page_config(page_title=APP_TITLE, page_icon="🎓", layout="centered")
    st.title(APP_TITLE)
    st.caption("Supports English, Hindi, Telugu/Tamil. Upload FAQs via sidebar.")

    init_state()
    if st.session_state.retriever is None:
        load_default_faqs()

    ui_lang = sidebar_controls()
    render_messages()

    if prompt := st.chat_input("Type your message..."):
        # Append user message to chat and context
        st.session_state.messages.append({"role": "user", "content": prompt, "time": datetime.now(timezone.utc).isoformat()})
        st.session_state.context_manager.add_user_turn(prompt)

        with st.chat_message("user"):
            st.markdown(prompt)

        # Get response
        response_text = answer_query(prompt, ui_lang)

        with st.chat_message("assistant"):
            st.markdown(response_text)

        # Log safely
        try:
            st.session_state.logger.log(
                session_id=st.session_state.session_id,
                user_text=prompt,
                bot_text=response_text,
                language=ui_lang,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
        except Exception as e:
            st.warning(f"Failed to write log: {e}")

        # Save assistant turn in chat history
        st.session_state.messages.append({"role": "assistant", "content": response_text, "time": datetime.now(timezone.utc).isoformat()})
        st.session_state.context_manager.add_bot_turn(response_text)


if __name__ == "__main__":
    main()
