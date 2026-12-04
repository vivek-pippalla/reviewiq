from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import CitationDTO


def citation_viewer(citations: list[CitationDTO]) -> None:
    if not citations:
        st.info("No citations were returned.")
        return
    st.markdown("#### Retrieved evidence")
    for citation in citations:
        source = citation.filename or citation.source_type or "Source"
        page = f" · page {citation.page}" if citation.page is not None else ""
        version = f" · v{citation.version}" if citation.version is not None else ""
        with st.expander(f"{source}{page}{version} · {citation.citation_id}"):
            st.write(citation.excerpt)
            if citation.retrieval_paths:
                st.caption("Retrieval: " + ", ".join(citation.retrieval_paths))
