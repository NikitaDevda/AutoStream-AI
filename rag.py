import json
import os
import chromadb
from chromadb.utils import embedding_functions

# Knowledge Base Load
KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.json")
with open(KB_PATH, "r") as f:
    KNOWLEDGE_BASE = json.load(f)

# ChromaDB Setup
_embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)
_client     = chromadb.Client()  
_collection = _client.get_or_create_collection(
    name="autostream_kb",
    embedding_function=_embed_fn,
    metadata={"hnsw:space": "cosine"}, 


def _build_chunks() -> list[dict]:
    """
    Knowledge base ke har section ko semantic chunks mein todna.
    Har chunk ek standalone fact hai taaki retrieval accurate ho.
    """
    kb     = KNOWLEDGE_BASE
    basic  = kb["pricing"]["basic"]
    pro    = kb["pricing"]["pro"]
    chunks = []

    chunks.append({
        "id"  : "pricing_basic",
        "text": (
            f"AutoStream Basic Plan costs {basic['price']} per month. "
            f"It includes {basic['videos_per_month']} videos per month at {basic['resolution']} resolution. "
            f"Features: {', '.join(basic['features'])}."
        ),
        "section": "pricing",
    })

    chunks.append({
        "id"  : "pricing_pro",
        "text": (
            f"AutoStream Pro Plan costs {pro['price']} per month. "
            f"It includes unlimited videos at {pro['resolution']} resolution. "
            f"Features: {', '.join(pro['features'])}."
        ),
        "section": "pricing",
    })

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


_populate_collection() 

# Main Retrieval Function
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
