"""Compare custom filters and source IDs using the same local embeddings."""

from collections.abc import Callable
import hashlib
import json
import re
from time import perf_counter

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from llama_index.core import VectorStoreIndex
from llama_index.core.embeddings import BaseEmbedding
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import ExactMatchFilter, MetadataFilters


CHUNKS = (
    ("east-pump", "east", "The east pump inspection interval is 12 days."),
    ("east-tank", "east", "The east tank volume is fifty liters."),
    ("west-pump", "west", "West pump: pump inspection interval; inspect the pump every 8 days."),
)
CASES = (
    ("pump inspection interval", "east", "east-pump"),
    ("tank volume", "east", "east-tank"),
    ("pump inspection interval", "west", "west-pump"),
    ("pump inspection interval", "unknown", None),
)


def embed(text: str) -> list[float]:
    """Use deterministic token counts to avoid network and model differences."""
    vector = [0.0] * 256
    for token in re.findall(r"\w+", text.casefold()):
        digest = hashlib.blake2b(token.encode(), digest_size=2).digest()
        vector[int.from_bytes(digest) % len(vector)] += 1
    return vector


class LangChainEmbedding(Embeddings):
    def embed_query(self, text: str) -> list[float]:
        return embed(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [embed(text) for text in texts]


class LlamaIndexEmbedding(BaseEmbedding):
    def _get_text_embedding(self, text: str) -> list[float]:
        return embed(text)

    def _get_query_embedding(self, query: str) -> list[float]:
        return embed(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return embed(query)


def build_langchain() -> Callable[[str, str], list[str]]:
    store = InMemoryVectorStore(LangChainEmbedding())
    store.add_documents(
        [Document(id=source, page_content=text, metadata={"site": site}) for source, site, text in CHUNKS]
    )

    def retrieve(query: str, site: str) -> list[str]:
        documents = store.similarity_search(
            query, k=1, filter=lambda document: document.metadata["site"] == site
        )
        return [document.id for document in documents]

    return retrieve


def build_llamaindex() -> Callable[[str, str], list[str]]:
    index = VectorStoreIndex(
        [
            TextNode(id_=source, text=text, metadata={"site": site}, excluded_embed_metadata_keys=["site"])
            for source, site, text in CHUNKS
        ],
        embed_model=LlamaIndexEmbedding(),
    )

    def retrieve(query: str, site: str) -> list[str]:
        filters = MetadataFilters(filters=[ExactMatchFilter(key="site", value=site)])
        retriever = index.as_retriever(similarity_top_k=1, filters=filters)
        return [result.node.node_id for result in retriever.retrieve(query)]

    return retrieve


def main() -> None:
    results = {}
    failed = False
    for name, build in (("langchain", build_langchain), ("llamaindex", build_llamaindex)):
        started = perf_counter()
        retrieve = build()
        queries = []
        for query, site, expected in CASES:
            actual = retrieve(query, site)
            matched = actual == ([expected] if expected is not None else [])
            failed |= not matched
            queries.append({"site": site, "query": query, "sources": actual, "matched": matched})
        results[name] = {"elapsed_ms": round((perf_counter() - started) * 1000, 2), "queries": queries}
    print(json.dumps(results, indent=2))
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
