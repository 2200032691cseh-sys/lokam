"""Compare local E5 retrieval with a fixed graph, metadata and lexical baseline."""

import argparse
import json
import statistics
import sys
import unicodedata
from pathlib import Path
from time import perf_counter

FIXTURE = Path(__file__).with_name("corpus.json")
TOP_K = 3
BATCH_SIZE = 4
DIMENSIONS = 384
MAX_P95_MS = 1000
MAX_PEAK_MIB = 1400


def terms(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return set(
        "".join(
            char
            if char.isalnum() or unicodedata.category(char).startswith("M")
            else " "
            for char in normalized
        ).split()
    )


def baseline_rank(case, documents):
    query_terms = terms(case["text"])

    def score(document):
        words = terms(document["text"])
        overlap = len(query_terms & words) / max(1, len(query_terms | words))
        graph = 4 if document["id"] in case["links"] else 0
        metadata = 1.5 if set(document["tags"]) & set(case["tags"]) else 0
        return graph + metadata + overlap

    return [
        document["id"]
        for document in sorted(
            documents, key=lambda document: (-score(document), document["id"])
        )
    ]


def metrics(cases, rankings):
    pools = {}
    for case, ranking in zip(cases, rankings, strict=True):
        retrieved = set(ranking[:TOP_K])
        relevant = set(case["relevant"])
        hits = len(retrieved & relevant)
        for label in ("all", case["locale"]):
            pools.setdefault(label, []).append((hits / TOP_K, hits / len(relevant)))
    return {
        label: {
            "precision_at_3": statistics.mean(precision for precision, _ in samples),
            "recall_at_3": statistics.mean(recall for _, recall in samples),
        }
        for label, samples in pools.items()
    }


def recommend_enablement(baseline, semantic, *, p95_ms, peak_mib):
    return (
        semantic["all"]["recall_at_3"] >= baseline["all"]["recall_at_3"] + 0.10 - 1e-9
        and semantic["all"]["precision_at_3"] >= baseline["all"]["precision_at_3"]
        and semantic["te"]["recall_at_3"] >= max(2 / 3, baseline["te"]["recall_at_3"])
        and p95_ms <= MAX_P95_MS
        and peak_mib <= MAX_PEAK_MIB
    )


def peak_memory_mib(memory):
    if hasattr(memory, "peak_wset"):
        return memory.peak_wset / 1024**2
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024**2 if sys.platform == "darwin" else 1024)


def main():
    import numpy as np
    import onnxruntime
    import psutil
    from tokenizers import Tokenizer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_dir", type=Path)
    args = parser.parse_args()
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    documents, cases = fixture["documents"], fixture["cases"]
    baseline = metrics(cases, [baseline_rank(case, documents) for case in cases])
    started = perf_counter()
    tokenizer = Tokenizer.from_file(str(args.model_dir / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.graph_optimization_level = (
        onnxruntime.GraphOptimizationLevel.ORT_ENABLE_BASIC
    )
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    session = onnxruntime.InferenceSession(
        str(args.model_dir / "model.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    required = {value.name for value in session.get_inputs()}
    load_ms = (perf_counter() - started) * 1000

    def encode(texts):
        encoded = tokenizer.encode_batch(texts)
        values = {
            "input_ids": np.asarray([entry.ids for entry in encoded], dtype=np.int64),
            "attention_mask": np.asarray(
                [entry.attention_mask for entry in encoded], dtype=np.int64
            ),
            "token_type_ids": np.asarray(
                [entry.type_ids for entry in encoded], dtype=np.int64
            ),
        }
        states = session.run(
            ["last_hidden_state"], {name: values[name] for name in required}
        )[0]
        mask = values["attention_mask"][..., None]
        pooled = (states * mask).sum(axis=1) / mask.sum(axis=1)
        normalized = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        if normalized.shape[1] != DIMENSIONS or not np.isfinite(normalized).all():
            raise ValueError("Unexpected or non-finite E5 embeddings.")
        return normalized

    passages = [f"passage: {document['text']}" for document in documents]
    queries = [f"query: {case['text']}" for case in cases]
    first_started = perf_counter()
    encode(queries[:1])
    first_ms = (perf_counter() - first_started) * 1000
    timings = []
    for text in queries * 3:
        began = perf_counter()
        encode([text])
        timings.append((perf_counter() - began) * 1000)
    index_started = perf_counter()
    index = np.concatenate(
        [
            encode(passages[i : i + BATCH_SIZE])
            for i in range(0, len(passages), BATCH_SIZE)
        ]
    )
    index_ms = (perf_counter() - index_started) * 1000
    vectors = np.concatenate(
        [
            encode(queries[i : i + BATCH_SIZE])
            for i in range(0, len(queries), BATCH_SIZE)
        ]
    )
    similarities = vectors @ index.T
    rankings = [
        [documents[i]["id"] for i in np.argsort(-row, kind="stable")]
        for row in similarities
    ]
    semantic = metrics(cases, rankings)
    mem = psutil.Process().memory_info()
    peak_mib = peak_memory_mib(mem)
    p95 = statistics.quantiles(timings, n=20, method="inclusive")[-1]
    print(
        json.dumps(
            {
                "model_load_ms": round(load_ms, 2),
                "first_query_ms": round(first_ms, 2),
                "warm_query_p50_ms": round(statistics.median(timings), 2),
                "warm_query_p95_ms": round(p95, 2),
                "index_batch_size": BATCH_SIZE,
                "index_ms": round(index_ms, 2),
                "peak_mib": round(peak_mib, 2),
                "baseline": baseline,
                "semantic": semantic,
                "eligible_for_staged_retrieval": recommend_enablement(
                    baseline, semantic, p95_ms=p95, peak_mib=peak_mib
                ),
                "per_case_top_3": {
                    case["id"]: ranking[:TOP_K]
                    for case, ranking in zip(cases, rankings, strict=True)
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
