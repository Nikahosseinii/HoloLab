"""A bounded tool router. The local model never gets a shell or arbitrary arguments."""
import json
import re

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ollama, retrieval, storage
from .experiment import simulate

MODEL_ERRORS = (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, IndexError)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    steps: int = Field(120, ge=10, le=1000)
    seed: int = Field(42, ge=0, le=999999)
    budget_kb: float = Field(40, ge=5, le=200)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=600)
    document_id: str | None = None
    local_ai: bool = False
    settings: Settings = Field(default_factory=Settings)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Enter a question.")
        return value.strip()


def run_experiment(settings):
    return storage.save_run(simulate(**settings.model_dump()))


def simple_plan(question):
    if re.search(r"\b(simulate|run (?:an? |the )?(?:comparison|simulation|experiment)|"
                 r"compare (?:the )?fixed (?:and|vs\.?|versus) adaptive)\b", question, re.I):
        return ["compare_policies"]
    return ["search_papers"]


def short_result(run):
    lines = [f"Synthetic run #{run['id']} at {run['budget_kb']:g} kB per step."]
    for key in ("fixed", "adaptive"):
        p = run[key]
        lines.append(f"{key.title()} averaged {p['mean_kb']:.2f} kB per step, with "
                     f"{p['outage_rate']:.1%} outages and {p['over_budget_rate']:.1%} over budget.")
    return " ".join(lines)


def ask(request):
    q, ai = request.question, request.local_ai
    trace, warnings, sources = [], [], []
    run = None
    names = simple_plan(q)
    if ai:
        try:
            names = ollama.plan(q)
            trace.append("Local tool selection")
        except MODEL_ERRORS:
            warnings.append("Local tool selection failed. Used simple routing. Check Ollama and qwen3:4b in Ubuntu.")
            ai = False
    if not ai:
        trace.append("Simple routing")

    if "search_papers" in names:
        try:
            sources, method = retrieval.search(q, request.document_id, ollama.embed if ai else None)
        except MODEL_ERRORS:
            warnings.append("Embedding lookup failed. Used word matching.")
            sources, method = retrieval.search(q, request.document_id)
        trace.append(method)
    if "compare_policies" in names:
        run = run_experiment(request.settings)
        trace.append("Synthetic comparison")
    if not run and not sources:
        return {"answer": "No strong match. Try the exact terms in your paper or choose another source.",
                "mode": "No match", "sources": [], "trace": trace, "warnings": warnings, "run": None}

    answer = short_result(run) if run else sources[0]["text"] + " [1]"
    mode = "Calculated summary" if run else "Top passage"
    if ai:
        evidence = {"passages": [{"ref": s["ref"], "text": s["text"][:1500]} for s in sources]}
        if run:
            evidence["synthetic_run"] = short_result(run)
        try:
            draft = ollama.generate(q, json.dumps(evidence, ensure_ascii=False))
            refs = re.findall(r"\[([^\]]+)\]", draft)
            allowed = {str(s["ref"]) for s in sources} | ({"Run"} if run else set())
            if not refs or not set(refs) <= allowed or (run and "Run" not in refs):
                raise ValueError("Missing or unknown citation")
            answer, mode = draft, "Local AI draft"
            trace.append("Cited generation")
        except MODEL_ERRORS:
            warnings.append("The model response failed or lacked valid citations. Showing direct evidence.")
    return {"answer": answer, "mode": mode, "sources": sources,
            "trace": trace, "warnings": warnings, "run": run}
