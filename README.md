## Multilingual Campus Chatbot (MVP)

A simple Streamlit-based multilingual FAQ chatbot for campus queries. Supports English, Hindi, and a regional language (Telugu/Tamil), maintains context, and logs conversations to SQLite.

### Features
- **Multilingual** (English, Hindi, Telugu/Tamil) via translation service
- **FAQ lookup** using keyword + TF-IDF fuzzy retrieval
- **Multi-turn context memory** (short window)
- **Fallback response** when unsure
- **Conversation logging** to SQLite (`logs/chat_logs.sqlite`)
- **FAQs easily updatable** via JSON/CSV or upload in the UI

### Project Structure
```
SHI CHATBOT/
├── app.py
├── requirements.txt
├── README.md
├── data/
│   ├── faqs.json
│   └── faqs.csv
└── src/
    ├── __init__.py
    ├── faq_store.py
    ├── translation.py
    ├── retriever.py
    ├── context.py
    └── logger.py
```

### Quickstart
1. Create and activate a virtual environment (recommended)
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Run the app:
```bash
streamlit run app.py
```

### Updating FAQs
- Edit `data/faqs.json` or `data/faqs.csv` directly, or
- Use the sidebar in the app to upload an updated JSON/CSV file. The app will hot-reload the FAQ store for the current session.

JSON format example:
```json
[
  {"question": "What are the fee payment deadlines?", "answer": "Fee deadlines are 15th Jan (Spring) and 15th Aug (Fall).", "tags": ["fees", "deadlines"]}
]
```

CSV format columns:
```
question,answer,tags
What are the fee payment deadlines?,Fee deadlines are 15th Jan (Spring) and 15th Aug (Fall).,"fees;deadlines"
```

### Notes
- The translation service uses `deep-translator` (Google Translate web). For production, consider official APIs with credentials.
- No sensitive data is stored in logs. Only text of turns, session id, language, and timestamp are stored.
- Optional: You may enable embeddings retrieval by installing `sentence-transformers` and/or `faiss-cpu` and extending `src/retriever.py`.

### Troubleshooting
- If translations fail, the app gracefully falls back to the original language (identity translation).
- If retrieval confidence is low, a fallback response is shown with admin contact info.
