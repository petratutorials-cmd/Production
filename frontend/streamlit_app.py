"""Streamlit chatbot — talks ONLY to the FastAPI backend (never GCS/DB directly). Spec §11.

Run:  streamlit run frontend/streamlit_app.py   (set BACKEND_URL)
"""
from __future__ import annotations

import os

import httpx
import streamlit as st

BACKEND = os.getenv("BACKEND_URL", "http://localhost:8080/api/v1")

st.set_page_config(page_title="ChatterBox RAG", page_icon="🎛️", layout="wide")
st.title("🎛️ ChatterBox — Lesson Knowledge Base")


def api_get(path: str):
    return httpx.get(f"{BACKEND}{path}", timeout=30).json()


def api_post(path: str, json: dict):
    return httpx.post(f"{BACKEND}{path}", json=json, timeout=120).json()


with st.sidebar:
    st.header("Corpus")
    root = st.text_input("Corpus root (Lessons/…)", value=os.getenv("CHATTERBOX_CORPUS_ROOT", "./corpus"))
    if st.button("Ingest / rebuild index"):
        with st.spinner("Indexing…"):
            st.json(api_post("/documents/ingest", {"corpus_root": root}))
    try:
        docs = api_get("/documents")
        bundles = [b["bundle_id"] for b in docs.get("bundles", [])]
    except Exception:  # noqa: BLE001
        bundles = []
    bundle = st.selectbox("Filter by lesson (optional)", ["(all)"] + bundles)
    audience = st.selectbox("Audience", ["(any)", "teacher", "student", "family"])

tab_chat, tab_search, tab_generate = st.tabs(["Chat", "Retrieval inspector", "Generate lesson"])

with tab_chat:
    q = st.text_input("Ask about the lessons", placeholder="How do children make the sound of rain?")
    if st.button("Ask") and q:
        payload = {"query": q, "k": 5}
        if bundle != "(all)":
            payload["bundle_id"] = bundle
        if audience != "(any)":
            payload["audience"] = audience
        res = api_post("/chat", payload)
        if res.get("insufficient_evidence"):
            st.warning(res["answer"])
        else:
            st.markdown(res["answer"])
        st.subheader("Citations")
        for c in res.get("citations", []):
            st.caption(f"[{c['doc_kind']}/{c['stage']}] {c['source_file']} — {c['chunk_id']}")

with tab_search:
    sq = st.text_input("Hybrid search", key="search")
    if st.button("Search") and sq:
        res = api_post("/retrieval/hybrid-search", {"text": sq, "k": 5, "hybrid": True})
        st.caption(f"mode: {res['mode']}")
        st.write("**Primary (hybrid + rerank)**")
        st.table(res["results"])
        st.write("**Expansions (section image + counterpart)**")
        st.table(res["expanded"])

with tab_generate:
    story = st.text_area("Story prompt", placeholder="A shy cloud named Nimbo learns to rumble like thunder…")
    slug = st.text_input("Lesson slug", value="nimbos-thunder")
    if st.button("Generate") and story:
        res = api_post("/lessons/generate", {"story_prompt": story, "new_slug": slug})
        lesson = res["lesson"]
        st.success(lesson["lesson_title"])
        for doc in lesson["documents"]:
            st.subheader(doc["doc_kind"])
            for s in doc["sections"]:
                st.markdown(f"**{s['title']}** — _{s['stage']}_  ·  image: `{s.get('image_ref') or '—'}`")
                st.write(s["body"])
