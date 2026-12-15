"""Automated multilingual evaluation runner (v14).

Deterministic, offline (use_llm=False): measures routing, script,
correction and context behaviour that must never regress.  Live
model quality is evaluated separately — this suite passing does
not claim frontier performance.
"""
from __future__ import annotations

import json
import os
import pathlib

from .answer import answer_question
from .router import classify

DEFAULT_PATH = pathlib.Path("training/eval/multilingual_eval.jsonl")


def load_cases(path=None) -> list[dict]:
    path = pathlib.Path(path or DEFAULT_PATH)
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def run_eval(retriever, cases=None) -> dict:
    cases = cases if cases is not None else load_cases()
    # Offline determinism: no provider calls in this suite.
    saved = {k: os.environ.pop(k) for k in list(os.environ)
             if k.endswith("_API_KEY")}
    results = []
    try:
        for case in cases:
            turns = case["turns"]
            question = turns[-1]["content"]
            history = turns[:-1]
            route = classify(question, has_history=bool(history))
            answer = answer_question(
                retriever, question, use_llm=False, route=route,
                history=history or None)
            failures = []
            for needle in case.get("expect_contains") or []:
                if needle not in answer.text:
                    failures.append(f"missing {needle!r}")
            for needle in case.get("expect_not_contains") or []:
                if needle in answer.text:
                    failures.append(f"contains forbidden {needle!r}")
            if case.get("expect_language") and \
                    route.language != case["expect_language"]:
                failures.append(
                    f"language {route.language} != "
                    f"{case['expect_language']}")
            if case.get("expect_intent") and \
                    route.intent != case["expect_intent"]:
                failures.append(
                    f"intent {route.intent} != "
                    f"{case['expect_intent']}")
            if case.get("expect_intent_any") and \
                    route.intent not in case["expect_intent_any"]:
                failures.append(f"intent {route.intent} not in "
                                f"{case['expect_intent_any']}")
            if case.get("expect_knowledge_mode") and \
                    route.knowledge_mode != \
                    case["expect_knowledge_mode"]:
                failures.append(
                    f"knowledge_mode {route.knowledge_mode} != "
                    f"{case['expect_knowledge_mode']}")
            if case.get("expect_correction") and not answer.correction:
                failures.append("correction not detected")
            if answer.verification and \
                    not answer.verification.get("passed"):
                failures.append(
                    "verification failed: "
                    + ",".join(answer.verification.get("failures")
                               or []))
            results.append({
                "id": case["id"], "category": case.get("category"),
                "passed": not failures, "failures": failures,
                "answer": answer.text[:200],
            })
    finally:
        os.environ.update(saved)
    passed = sum(r["passed"] for r in results)
    return {"total": len(results), "passed": passed,
            "pass_rate": round(passed / len(results), 4)
            if results else 0.0, "results": results}


def main() -> int:
    from .ingest import ingest_many
    from .retrieval import HybridRetriever
    chunks = ingest_many([("data/corpus", "corpus"),
                          ("data/datasets", "dataset")])
    report = run_eval(HybridRetriever(chunks))
    for r in report["results"]:
        print(("PASS " if r["passed"] else "FAIL ") + r["id"]
              + ("" if r["passed"] else f" — {r['failures']}"))
    print(f"{report['passed']}/{report['total']} passed "
          f"({report['pass_rate']:.1%})")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
