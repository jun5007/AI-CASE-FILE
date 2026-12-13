import json
import math
import time

from pathlib import Path
from urllib.request import Request, urlopen
from collections import OrderedDict


MODEL = "Qwen3-Embedding-0.6B-Q8_0.gguf"
DIMENSION = 1024

QUERY_PREFIX = (
    "Instruct: Given a question, retrieve "
    "relevant investigation evidence.\n"
    "Query: "
)


def validate_vector(vector):

    if not isinstance(vector, list):
        raise ValueError("Invalid vector")

    if len(vector) != DIMENSION:
        raise ValueError("Unexpected vector dimension")

    if not all(
        type(x) in (int, float)
        and math.isfinite(x)
        for x in vector
    ):
        raise ValueError("Invalid vector values")

    norm = math.sqrt(
        sum(x*x for x in vector)
    )

    if abs(norm - 1.0) >= 0.01:
        raise ValueError("Vector not normalized")

    return vector


def cosine_similarity(a, b):

    validate_vector(a)
    validate_vector(b)

    dot = sum(
        x*y for x, y in zip(a, b)
    )

    norm_a = math.sqrt(
        sum(x*x for x in a)
    )

    norm_b = math.sqrt(
        sum(x*x for x in b)
    )

    return max(
        -1.0,
        min(1.0, dot / (norm_a * norm_b))
    )


class LocalEmbeddingClient:

    def __init__(
        self,
        key_file,
        port=8783,
    ):

        if port != 8783:
            raise ValueError("Unregistered embedding port")

        self.base = (
            "http://127.0.0.1:" + str(port)
        )

        self.key_file = Path(
            key_file
        ).resolve()

        self.model = MODEL
        self.calls = 0

    def _request(
        self,
        endpoint,
        payload=None,
    ):

        headers = {
            "Authorization": (
                "Bearer "
                + self.key_file.read_text().strip()
            ),
            "Content-Type": "application/json",
        }

        body = (
            json.dumps(
                payload,
                ensure_ascii=False,
            ).encode("utf-8")
            if payload is not None
            else None
        )

        request = Request(
            self.base + endpoint,
            headers=headers,
            data=body,
        )

        with urlopen(
            request, timeout=30
        ) as response:
            return json.load(response)

    def check_model(self):

        data = self._request("/v1/models")

        model_id = data["data"][0]["id"]

        if Path(model_id).name != MODEL:
            raise ValueError("Unexpected embedding model")

        self.model = model_id

        return MODEL

    def embed(self, text, *, query=False):

        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > 1000
        ):
            raise ValueError("Invalid embedding input")

        formatted = (
            QUERY_PREFIX + text
            if query
            else text
        )

        result = self._request(
            "/v1/embeddings",
            {
                "model": self.model,
                "input": formatted,
                "encoding_format": "float",
            },
        )

        self.calls += 1

        return validate_vector(
            result["data"][0]["embedding"]
        )


class DenseRetriever:

    def __init__(
        self,
        embedding_client,
        cache_size=256,
    ):

        if cache_size < 1:
            raise ValueError("Invalid cache size")

        self.client = embedding_client
        self.cache_size = cache_size
        self.cache = OrderedDict()
        self.cache_hits = 0

    def document_vector(self, text):

        key = (MODEL, text)

        if key in self.cache:

            self.cache_hits += 1

            self.cache.move_to_end(key)

            return self.cache[key]

        vector = validate_vector(
            self.client.embed(text)
        )

        self.cache[key] = vector

        if len(self.cache) > self.cache_size:
            self.cache.popitem(last=False)

        return vector

    def retrieve(
        self,
        question,
        documents,
        discovered_evidence_ids,
        *,
        top_k=3,
    ):

        if not question.strip() or top_k < 1:
            return []

        discovered = set(
            discovered_evidence_ids
        )

        # Access filtering happens before embedding.
        eligible = []

        for document in documents:

            if document["evidence_id"] not in discovered:
                continue

            if document.get("source_type") != "canonical":
                continue

            if document.get("verification_status") != "verified":
                continue

            eligible.append(document)

        if not eligible:
            return []

        query_vector = validate_vector(
            self.client.embed(
                question,
                query=True,
            )
        )

        ranked = []

        for document in eligible:

            vector = self.document_vector(
                document["text"]
            )

            score = cosine_similarity(
                query_vector,
                vector,
            )

            ranked.append({
                "evidence_id": document["evidence_id"],
                "document_id": document["document_id"],
                "text": document["text"],
                "source_type": "canonical",
                "verification_status": "verified",
                "score": score,
                "retrieval_method": "dense",
            })

        ranked.sort(
            key=lambda item: (
                -item["score"],
                item["document_id"],
            )
        )

        return ranked[:top_k]
