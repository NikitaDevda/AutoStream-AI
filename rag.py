# """
# rag.py - RAG (Retrieval-Augmented Generation) Pipeline
# Loads the local knowledge base and retrieves relevant context
# based on the user's query using keyword matching + scoring.
# """

# import json
# import os
# from typing import Optional

# # ── Load knowledge base once at import time ──────────────────────────────────
# KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.json")

# with open(KB_PATH, "r") as f:
#     KNOWLEDGE_BASE = json.load(f)


# # ── Helpers ───────────────────────────────────────────────────────────────────

# def _format_pricing() -> str:
#     """Return a nicely formatted pricing string from the knowledge base."""
#     pricing = KNOWLEDGE_BASE["pricing"]
#     basic = pricing["basic"]
#     pro = pricing["pro"]

#     basic_features = "\n    ".join(f"• {feat}" for feat in basic["features"])
#     pro_features = "\n    ".join(f"• {feat}" for feat in pro["features"])

#     return (
#         f"AutoStream Pricing Plans:\n\n"
#         f"📦 {basic['name']} — {basic['price']}\n"
#         f"    {basic_features}\n\n"
#         f"🚀 {pro['name']} — {pro['price']}\n"
#         f"    {pro_features}"
#     )


# def _format_policies() -> str:
#     """Return all company policies as a readable string."""
#     policies = KNOWLEDGE_BASE["policies"]
#     lines = ["AutoStream Policies:\n"]
#     for key, val in policies.items():
#         lines.append(f"📌 {val['title']}: {val['detail']}")
#     return "\n".join(lines)


# def _format_faqs(query: str) -> str:
#     """Return FAQs relevant to the query."""
#     faqs = KNOWLEDGE_BASE["faqs"]
#     query_lower = query.lower()
#     relevant = []

#     for faq in faqs:
#         if any(word in faq["question"].lower() or word in faq["answer"].lower()
#                for word in query_lower.split()):
#             relevant.append(f"Q: {faq['question']}\nA: {faq['answer']}")

#     return "\n\n".join(relevant) if relevant else ""


# # ── Main retrieval function ───────────────────────────────────────────────────

# def retrieve_context(query: str) -> str:
#     """
#     Given a user query, retrieve the most relevant context
#     from the local knowledge base.

#     Returns a string to be injected into the LLM prompt.
#     """
#     query_lower = query.lower()
#     context_parts = []

#     # Keywords for each section
#     pricing_keywords  = ["price", "pricing", "cost", "plan", "basic", "pro",
#                          "how much", "cheap", "expensive", "subscription", "per month",
#                          "pay", "afford", "rupee", "dollar", "$", "fee", "charge"]

#     policy_keywords   = ["refund", "cancel", "support", "trial", "policy",
#                          "return", "money back", "help", "contact", "7 day",
#                          "customer", "upgrade", "downgrade"]

#     feature_keywords  = ["feature", "caption", "4k", "720p", "resolution",
#                          "unlimited", "video", "edit", "ai", "music",
#                          "watermark", "brand", "subtitle", "language",
#                          "platform", "youtube", "instagram", "tiktok",
#                          "format", "mp4", "export"]

#     # Score each section
#     if any(kw in query_lower for kw in pricing_keywords):
#         context_parts.append(_format_pricing())

#     if any(kw in query_lower for kw in policy_keywords):
#         context_parts.append(_format_policies())

#     if any(kw in query_lower for kw in feature_keywords):
#         # Add features from both plans
#         pricing = KNOWLEDGE_BASE["pricing"]
#         feat_text = (
#             "AutoStream Features:\n\n"
#             "Basic Plan Features:\n" +
#             "\n".join(f"• {f}" for f in pricing["basic"]["features"]) +
#             "\n\nPro Plan Features:\n" +
#             "\n".join(f"• {f}" for f in pricing["pro"]["features"])
#         )
#         context_parts.append(feat_text)

#     # Always check FAQs for relevant info
#     faq_text = _format_faqs(query)
#     if faq_text:
#         context_parts.append("Related FAQs:\n" + faq_text)

#     # Fallback: return full knowledge base summary
#     if not context_parts:
#         context_parts.append(_format_pricing())
#         context_parts.append(_format_policies())

#     return "\n\n---\n\n".join(context_parts)


# def get_full_kb_summary() -> str:
#     """Return a full summary of the product for initial context."""
#     kb = KNOWLEDGE_BASE
#     return (
#         f"Product: {kb['product_name']} — {kb['tagline']}\n\n"
#         + _format_pricing()
#         + "\n\n"
#         + _format_policies()
#     )










"""
rag.py  —  Semantic RAG Pipeline (ChromaDB + Sentence-Transformers)
============================================================
Purana approach: Keyword matching  ❌  ("pricing" keyword dhundho)
Naya approach  : Vector embeddings ✅  ("cost" ya "kitna" bhi kaam karega)

Install:
    pip install chromadb sentence-transformers
"""

import json
import os

import chromadb
from chromadb.utils import embedding_functions

# ── Knowledge Base Load ───────────────────────────────────────────────────────
KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.json")
with open(KB_PATH, "r") as f:
    KNOWLEDGE_BASE = json.load(f)

# ── ChromaDB Setup ────────────────────────────────────────────────────────────
# all-MiniLM-L6-v2: Lightweight model, no GPU needed, ~80MB download (ek baar)
_embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)
_client     = chromadb.Client()  # In-memory client (production mein PersistentClient use karo)
_collection = _client.get_or_create_collection(
    name="autostream_kb",
    embedding_function=_embed_fn,
    metadata={"hnsw:space": "cosine"},  # Cosine similarity
)


# ── Chunks banana: KB → meaningful text blocks ────────────────────────────────
def _build_chunks() -> list[dict]:
    """
    Knowledge base ke har section ko semantic chunks mein todna.
    Har chunk ek standalone fact hai taaki retrieval accurate ho.
    """
    kb     = KNOWLEDGE_BASE
    basic  = kb["pricing"]["basic"]
    pro    = kb["pricing"]["pro"]
    chunks = []

    # Pricing — basic
    chunks.append({
        "id"  : "pricing_basic",
        "text": (
            f"AutoStream Basic Plan costs {basic['price']} per month. "
            f"It includes {basic['videos_per_month']} videos per month at {basic['resolution']} resolution. "
            f"Features: {', '.join(basic['features'])}."
        ),
        "section": "pricing",
    })

    # Pricing — pro
    chunks.append({
        "id"  : "pricing_pro",
        "text": (
            f"AutoStream Pro Plan costs {pro['price']} per month. "
            f"It includes unlimited videos at {pro['resolution']} resolution. "
            f"Features: {', '.join(pro['features'])}."
        ),
        "section": "pricing",
    })

    # Pricing — comparison (jab "difference" ya "compare" puchha jaye)
    chunks.append({
        "id"  : "pricing_comparison",
        "text": (
            f"AutoStream has two plans. "
            f"Basic is {basic['price']}/month: {basic['videos_per_month']} videos, {basic['resolution']}, email support only. "
            f"Pro is {pro['price']}/month: unlimited videos, {pro['resolution']}, AI captions in 30+ languages, "
            f"custom branding, 500+ music tracks, 24/7 priority support."
        ),
        "section": "pricing",
    })

    # Policies
    for key, val in kb["policies"].items():
        chunks.append({
            "id"     : f"policy_{key}",
            "text"   : f"{val['title']}: {val['detail']}",
            "section": "policy",
        })

    # FAQs
    for i, faq in enumerate(kb["faqs"]):
        chunks.append({
            "id"     : f"faq_{i}",
            "text"   : f"Question: {faq['question']} Answer: {faq['answer']}",
            "section": "faq",
        })

    return chunks


def _populate_collection() -> None:
    """Chunks ko ChromaDB mein dalo — sirf pehli baar."""
    if _collection.count() > 0:
        return
    chunks = _build_chunks()
    _collection.add(
        ids       = [c["id"]   for c in chunks],
        documents = [c["text"] for c in chunks],
        metadatas = [{"section": c["section"]} for c in chunks],
    )


_populate_collection()  # Module import hote hi run hoga


# ── Main Retrieval Function ───────────────────────────────────────────────────
def retrieve_context(query: str, n_results: int = 3) -> str:
    """
    User ki query ke liye ChromaDB mein semantic similarity search.

    Examples:
        "cost"              → pricing chunks milenge  ✅
        "kitna paisa"       → pricing chunks milenge  ✅
        "wapas karna"       → refund policy milegi    ✅
        "AI subtitles"      → pro features + faq      ✅
        "I don't want pro"  → comparison chunk        ✅

    Args:
        query     : User ka message
        n_results : Top-k chunks (default 3)

    Returns:
        Formatted context string for LLM prompt
    """
    if not query.strip():
        return get_full_kb_summary()

    results = _collection.query(
        query_texts=[query],
        n_results=min(n_results, _collection.count()),
    )

    documents = results.get("documents", [[]])[0]
    distances = results.get("distances", [[]])[0]

    # Cosine distance: 0.0 = identical, 1.0 = completely different
    # Threshold 0.75 mein badlav karo agar results off lag rahe hain
    SIMILARITY_THRESHOLD = 0.75
    relevant = [
        doc for doc, dist in zip(documents, distances)
        if dist < SIMILARITY_THRESHOLD
    ]

    if not relevant:
        return get_full_kb_summary()  # Fallback

    return "Relevant AutoStream Information:\n\n" + "\n\n---\n\n".join(relevant)


def get_full_kb_summary() -> str:
    """Full product summary — initial greeting ya fallback ke liye."""
    kb    = KNOWLEDGE_BASE
    basic = kb["pricing"]["basic"]
    pro   = kb["pricing"]["pro"]
    return (
        f"Product: {kb['product_name']} — {kb['tagline']}\n\n"
        f"BASIC PLAN ({basic['price']}/mo): {', '.join(basic['features'])}\n\n"
        f"PRO PLAN ({pro['price']}/mo): {', '.join(pro['features'])}\n\n"
        "POLICIES:\n"
        + "\n".join(f"• {v['title']}: {v['detail']}" for v in kb["policies"].values())
    )