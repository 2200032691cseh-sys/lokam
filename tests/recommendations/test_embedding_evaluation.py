import json

import pytest
from evaluate_embeddings import (
    FIXTURE,
    baseline_rank,
    metrics,
    recommend_enablement,
    terms,
)


def test_lok_042_corpus_and_lexical_baseline_are_repeatable():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    documents, cases = fixture["documents"], fixture["cases"]
    document_ids = {document["id"] for document in documents}
    assert len(document_ids) == len(documents)
    assert {case["locale"] for case in cases} == {"en", "te", "mixed"}
    assert all(
        len(case["relevant"]) == 2 and set(case["relevant"]) <= document_ids
        for case in cases
    )
    assert terms("Hyderabad చరిత్ర") == {"hyderabad", "చరిత్ర"}
    ranked = [baseline_rank(case, documents) for case in cases]
    assert ranked[0][0] == "cloth"
    assert ranked == [baseline_rank(case, list(reversed(documents))) for case in cases]
    report = metrics(cases, ranked)
    assert 0 < report["all"]["recall_at_3"] <= 1


@pytest.mark.parametrize(
    ("p95_ms", "peak_mib", "telugu", "expected"),
    [
        (950, 1380, 0.80, True),
        (1100, 1380, 0.80, False),
        (950, 1500, 0.80, False),
        (950, 1380, 0.59, False),
    ],
)
def test_lok_042_gate_requires_quality_cpu_and_memory(
    p95_ms, peak_mib, telugu, expected
):
    baseline = {
        "all": {"recall_at_3": 0.60, "precision_at_3": 0.40},
        "te": {"recall_at_3": 0.60},
    }
    semantic = {
        "all": {"recall_at_3": 0.75, "precision_at_3": 0.50},
        "te": {"recall_at_3": telugu},
    }
    assert (
        recommend_enablement(baseline, semantic, p95_ms=p95_ms, peak_mib=peak_mib)
        is expected
    )
