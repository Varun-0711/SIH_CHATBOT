import os
from typing import Optional, List, Dict

import google.generativeai as genai


DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")


def _ensure_configured() -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
    genai.configure(api_key=api_key)


def generate_with_gemini(
    prompt: str,
    context_chunks: Optional[List[Dict]] = None,
    model_name: Optional[str] = None,
    fallback_contact: Optional[str] = None,
) -> str:
    """
    Generate a response using Google Gemini, optionally grounded with retrieved FAQ chunks.

    :param prompt: The user prompt in English.
    :param context_chunks: Optional list of FAQ dicts with keys like 'question' and 'answer'.
    :param model_name: Optional override for the Gemini model name.
    :return: Model response text.
    """
    _ensure_configured()

    contact_line = (
        f" If unsure or missing, advise the user to contact: {fallback_contact}." if fallback_contact else ""
    )
    system_preamble = (
        "You are a campus educational FAQ assistant for a university. "
        "Stay strictly within educational and campus FAQs: admissions, fees, scholarships, exams, schedules, holidays, departments, contacts, rules, services. "
        "Be concise. If information is not present in the provided context, say you don't know." + contact_line + " "
        "Politely refuse unrelated topics."
    )

    context_text = ""
    if context_chunks:
        lines = []
        for i, ch in enumerate(context_chunks, start=1):
            q = ch.get("question", "").strip()
            a = ch.get("answer", "").strip()
            if q or a:
                lines.append(f"[{i}] Q: {q}\nA: {a}")
        if lines:
            context_text = "\n\nContext:\n" + "\n\n".join(lines)

    full_prompt = f"{system_preamble}{context_text}\n\nUser question: {prompt}\n\nAnswer:"

    model_id = model_name or DEFAULT_GEMINI_MODEL
    model = genai.GenerativeModel(model_id)
    response = model.generate_content(full_prompt)

    if not response or not getattr(response, "text", None):
        return ""

    return response.text.strip()



