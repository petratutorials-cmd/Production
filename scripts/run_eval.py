"""Build the index and print the retrieval evaluation baseline (spec §14)."""
import argparse

from app.orchestration.pipeline import RagPipeline
from tests.evaluation.evaluate import evaluate, load_golden

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--golden", default="tests/evaluation/golden.json")
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()
    pipe = RagPipeline().build_index(a.corpus)
    print(evaluate(pipe, load_golden(a.golden), k=a.k))
