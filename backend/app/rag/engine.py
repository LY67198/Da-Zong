"""RAG engine - placeholder for Week 1. Full LangChain + Qwen + Chroma in Week 2."""
from typing import Optional

from app.core.config import settings


class RAGEngine:
    """RAG retrieval engine. Week 1: mock mode. Week 2: LangChain pipeline."""

    def __init__(self) -> None:
        self._ready = False

    @property
    def is_ready(self) -> bool:
        return self._ready

    def initialize(self) -> None:
        """Initialize Chroma client and Qwen embedding. Week 2."""
        # TODO Week 2:
        # from langchain_community.embeddings import QianfanEmbeddingsEndpoint
        # from langchain_chroma import Chroma
        # embeddings = QianfanEmbeddingsEndpoint(...)
        # self.vector_store = Chroma(
        #     persist_directory=str(settings.chroma_dir),
        #     embedding_function=embeddings,
        # )
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        self._ready = True

    def retrieve(
        self, query: str, clause_type: str = "", top_k: int = 3
    ) -> list[dict]:
        """Search for relevant knowledge fragments. Week 1: mock."""
        # TODO Week 2: real LangChain retriever
        return []

    def index_document(
        self, doc_id: str, title: str, source_type: str, chunks: list[str]
    ) -> int:
        """Index document chunks into Chroma. Week 1: no-op. Week 2: real."""
        return len(chunks)


rag_engine = RAGEngine()
