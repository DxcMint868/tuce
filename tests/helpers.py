from pathlib import Path

from tuce.evidence import load_case
from tuce.sources import load_sources

ROOT = Path(__file__).resolve().parent.parent
CASE_DIR = ROOT / "corpus" / "luxshare-nghean-2"
PROJECT = "2010091588"


def case():
    return load_case(CASE_DIR)


def sources():
    return load_sources(CASE_DIR)


def question(product="headphones_audio_components", measure="planned_capacity"):
    from tuce.compare import Question

    return Question(project_id=PROJECT, product_key=product, measure=measure, text="test")
