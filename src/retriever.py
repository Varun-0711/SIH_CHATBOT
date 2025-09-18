from typing import List, Dict, Any, Optional, Tuple

import numpy as np
from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class Retriever:
    """Retrieves the best matching FAQ using TF-IDF cosine + fuzzy matching.

    Returns (best_faq_dict, confidence_score[0..1]).
    """

    def __init__(self, faqs: List[Dict[str, Any]]):
        self.faqs = faqs
        # Index both question and answer for better recall
        self.corpus = [
            (f.get("question", "") + " \n " + f.get("answer", "")).strip()
            for f in faqs
        ]
        self._build_index()

    def _build_index(self) -> None:
        self.vectorizer = TfidfVectorizer(stop_words="english")
        if self.corpus:
            self.matrix = self.vectorizer.fit_transform(self.corpus)
        else:
            self.matrix = None

    def retrieve_best(self, query: str) -> Tuple[Optional[Dict[str, Any]], float]:
        top, scores = self.retrieve_top_k(query, k=1)
        if not top:
            return None, 0.0
        return top[0], float(scores[0])

    def retrieve_top_k(self, query: str, k: int = 3) -> Tuple[List[Dict[str, Any]], List[float]]:
        if not self.faqs or not query:
            return [], []

        scores = []
        if self.matrix is not None:
            q_vec = self.vectorizer.transform([query])
            cos = cosine_similarity(q_vec, self.matrix).flatten()
            scores.append(cos)
        else:
            scores.append(np.zeros(len(self.faqs)))

        # Fuzzy partial ratio on questions
        fuzzy_scores = np.array([fuzz.partial_ratio(query, doc) / 100.0 for doc in self.corpus], dtype=float)
        scores.append(fuzzy_scores)

        # Combine (simple average)
        combined = np.mean(np.vstack(scores), axis=0)
        order = np.argsort(-combined)[:k]
        top_faqs = [self.faqs[int(i)] for i in order]
        top_scores = [float(combined[int(i)]) for i in order]
        return top_faqs, top_scores
