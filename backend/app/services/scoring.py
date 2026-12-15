from collections import Counter
import hashlib
import json
import math
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import JobRequirementCache, utcnow
from backend.app.services.skills import (
    _build_term_regex,
    _parse_resume_lines,
    canonicalize_skill,
    evaluate_skill_match,
    evaluate_skill_evidence,
    extract_skills_from_text,
    load_base_lexicon,
    load_skill_relationships,
    get_active_lexicon,
)

SECTION_HEADERS = {
    "summary",
    "profile",
    "objective",
    "experience",
    "work experience",
    "employment",
    "skills",
    "technical skills",
    "projects",
    "education",
    "certifications",
    "achievements",
    "publications",
}

MODEL_TIER_MAP: Dict[str, Tuple[str, str]] = {
    "light": ("Qwen/Qwen3-Embedding-0.6B", "Qwen/Qwen3-Reranker-0.6B"),
    "balanced": ("Qwen/Qwen3-Embedding-4B", "Qwen/Qwen3-Reranker-4B"),
    "max": ("Qwen/Qwen3-Embedding-8B", "Qwen/Qwen3-Reranker-8B"),
}

EMBED_INSTRUCT = "Given a job requirement, retrieve the resume line that demonstrates it"
RERANK_INSTRUCT = (
    "Given a job requirement, judge whether the resume line demonstrates real hands-on experience satisfying it."
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "of", "on", "or", "that", "the", "to", "with", "will", "we",
    "you", "your", "our", "must", "should", "able", "years", "year", "experience",
}

TOKEN_RE = re.compile(r"[a-z0-9_+#.-]+", re.IGNORECASE)

_qwen_cache: Dict[str, Dict[str, Any]] = {}
_sbert_cache: Dict[str, Any] = {}

# ------------------------------------------------------------------ #
# Requirement-level blend defaults (reranker / embedding / skills)    #
# ------------------------------------------------------------------ #
DEFAULT_REQUIREMENT_WEIGHTS: Dict[str, float] = {
    "reranker": 0.20,
    "embedding": 0.30,
    "skills": 0.50,
}

# ------------------------------------------------------------------ #
# JD profile weights (per-factor, out of 100).                        #
# The profile is selected from the JD wording, never the candidate.   #
# ------------------------------------------------------------------ #
DEFAULT_PROFILE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "experienced": {
        "practical_experience": 40,
        "technical_skills": 30,
        "semantic_relevance": 15,
        "projects": 10,
        "education": 3,
        "certifications": 2,
    },

    "fresher": {
        "practical_experience": 20,
        "technical_skills": 30,
        "semantic_relevance": 15,
        "projects": 25,
        "education": 5,
        "certifications": 5,
    },

    "internship": {
        "practical_experience": 10,
        "technical_skills": 30,
        "semantic_relevance": 15,
        "projects": 35,
        "education": 5,
        "certifications": 5,
    },
}

# Practical-evidence aliases: concrete tools/technologies that demonstrate a
# broader skill. Recognised when matching requirement terms against resume text
# so hands-on evidence (AWS EKS, pytest suites) counts as the parent skill.
PRACTICAL_ALIASES: Dict[str, List[str]] = {
    "aws": ["eks", "ec2", "s3", "lambda", "rds", "cloudfront", "elastic beanstalk", "amazon web services"],
    "azure": ["aks", "azure devops", "azure functions"],
    "gcp": ["gke", "google cloud"],
    "pytest": ["unit test", "unit tests", "unittest", "test suites", "integration test", "integration tests", "test coverage"],
    "unittest": ["pytest", "unit tests"],
    "docker": ["containers", "containerised", "containerized"],
    "kubernetes": ["k8s", "eks", "aks", "gke"],
    "postgresql": ["postgres"],
    "mysql": ["sql queries"],
    "typescript": ["ts"],
    "react": ["reactjs", "react.js"],
    "github actions": ["ci/cd", "cicd", "ci pipelines"],
    "sql": ["sql queries", "queries", "query"],
    # Contextual evidence: a CS degree and algorithm practice substantiate DSA
    "data structures and algorithms": [
        "dsa", "algorithms", "data structures", "computer science",
        "leetcode", "algorithm problems", "competitive programming",
    ],
}

# A resume line counts as practical evidence only if it pairs an action verb
# with a concrete technology (prevents keyword-stuffed lines from counting).
ACTION_VERB_RE = re.compile(
    r"\b(built|developed|deployed|designed|implemented|managed|optimis?zed|wrote|integrated|migrated|configured|maintained|led|automated|created|architected|collaborated|shipped|delivered|scaled|refactored|authored|containeris?zed|assisted)\b",
    re.IGNORECASE,
)
PRACTICAL_TOOL_RE = re.compile(
    r"\b(eks|ec2|s3|lambda|rds|aks|gke|docker|kubernetes|k8s|pytest|unittest|jenkins|github actions|gitlab ci|terraform|ansible|redis|celery|postgres(?:ql)?|mysql|mongodb|nginx|fastapi|flask|django|react|typescript|node(?:\.js)?|spring|microservices?|rest api|apis?|pipelines?|pytest)\b",
    re.IGNORECASE,
)
YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*years?", re.IGNORECASE)
DEGREE_RE = re.compile(
    r"\b(b\.?tech|b\.?e\b|b\.?com|bca|bba|bachelor(?:'s)?|b\.?sc|master(?:'s)?|m\.?tech|m\.?sc|mba|ph\.?d|diploma)\b",
    re.IGNORECASE,
)
CERT_RE = re.compile(
    r"\b(certifi(?:ed|cation)s?[^\n]{0,60}|aws certified|ccna|pmp|csm|scrum master)\b",
    re.IGNORECASE,
)
PROJECTS_HEADER_RE = re.compile(r"^\s*projects?\s*:?\s*$", re.IGNORECASE)

# Short-lived in-process cache for resume doc embeddings.
# Key: sha256(masked_resume_text) → ndarray of shape (D, dim).
# Avoids re-encoding the same resume when an admin triggers batch re-analysis
# or a candidate re-applies without changing their CV.
_doc_emb_cache: Dict[str, Any] = {}


def split_jd_requirements(jd_text: str) -> List[str]:
    """Extract requirements without removing numeric durations."""

    if not jd_text or not jd_text.strip():
        return []

    reqs = []

    for raw in jd_text.splitlines():

        line = re.sub(
            r"^\s*(?:[\u2022*\-]\s*|\(?\d+[.)]\s+)*",
            "",
            raw,
        ).strip()

        if len(line) < 6:
            continue

        if line.rstrip(":").lower() in SECTION_HEADERS:
            continue

        reqs.append(line)

    if not reqs:
        reqs = [
            s.strip()
            for s in re.split(r"[;\n]+", jd_text)
            if len(s.strip()) >= 6
        ]

    return reqs


def split_resume_section_lines(masked_resume: str) -> List[Dict[str, str]]:
    """Split masked resume text into section-tagged lines."""
    if not masked_resume or not masked_resume.strip():
        return []
    current_section = "General"
    tagged: List[Dict[str, str]] = []
    for raw in masked_resume.splitlines():
        line = raw.strip()
        if not line:
            continue
        header_candidate = line.rstrip(":").lower()
        if header_candidate in SECTION_HEADERS and len(line.split()) <= 3:
            current_section = line.rstrip(":").title()
            continue
        cleaned = re.sub(r"^[\s•*\-]+", "", line).strip()
        if len(cleaned) < 4:
            continue
        tagged.append(
            {
                "section": current_section,
                "text": cleaned,
                "tagged_text": f"[{current_section}] {cleaned}",
            }
        )
    return tagged


def _tokenize(text: str) -> List[str]:
    tokens = [t.lower().strip(".,;:()") for t in TOKEN_RE.findall(text or "")]
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def _balanced_and(values):
    """Reward supported coverage while penalizing missing skills."""

    if not values:
        return 0.0

    values = [
        max(0.0, min(1.0, float(v)))
        for v in values
    ]

    average = sum(values) / len(values)
    weakest = min(values)

    return 0.85 * average + 0.15 * weakest


def _bm25_index(docs):
    counts = [Counter(_tokenize(d)) for d in docs]
    df = Counter(t for c in counts for t in c)
    lengths = [sum(c.values()) for c in counts]
    return counts, df, lengths, max(1.0, sum(lengths) / max(1, len(docs)))


def _hybrid_rank(query, dense, index, top_k):
    counts, df, lengths, avg = index
    n = len(counts)
    lexical = np.zeros(n)
    for i, c in enumerate(counts):
        for t in set(_tokenize(query)):
            f = c.get(t, 0)
            if f:
                idf = math.log(1 + (n - df[t] + .5) / (df[t] + .5))
                lexical[i] += idf * f * 2.5 / (f + 1.5 * (.25 + .75 * lengths[i] / avg))
    fused = np.zeros(n)
    for rank, i in enumerate(np.argsort(-np.asarray(dense), kind="stable")):
        fused[i] += 1 / (60 + rank + 1)
    for rank, i in enumerate(np.argsort(-lexical, kind="stable")):
        if lexical[i] > 0:
            fused[i] += 1 / (60 + rank + 1)
    return np.argsort(-fused, kind="stable")[:top_k].astype(int).tolist()


def _augment_job_skills(job_skills, requirements, lexicon):
    # Explicit administrator choices take precedence. Inferred skills are
    # optional unless the administrator explicitly marks them mandatory.
    result = [dict(x) for x in (job_skills or [])]
    seen = set()
    for x in result:
        for part in re.split(r"\s+or\s+|\s+/\s+", str(x.get("skill_name", "")), flags=re.I):
            seen.add(canonicalize_skill(part, lexicon))
    for req in requirements:
        groups = re.split(r"\s+or\s+|\s+/\s+", req, flags=re.I)
        extracted = [list(dict.fromkeys(canonicalize_skill(k, lexicon) for k in extract_skills_from_text(g, lexicon=lexicon))) for g in groups]
        # Do not flatten alternatives into independent mandatory skills.
        if len(groups) > 1:
            if all(len(g) == 1 for g in extracted):
                names = [g[0] for g in extracted]
                if not any(k in seen for k in names):
                    result.append({"skill_name": " or ".join(names), "must_have": False})
                    seen.update(names)
            continue
        for k in extracted[0]:
            if k and k not in seen:
                result.append({"skill_name": k, "must_have": False})
                seen.add(k)
    return result


def _fake_embed_similarity(q_tokens: set[str], doc: str) -> float:
    d_tokens = set(_tokenize(doc))
    if not q_tokens or not d_tokens:
        return 0.0
    overlap = len(q_tokens & d_tokens)
    # Use Jaccard similarity instead of geometric mean — better at surfacing partial matches
    union = len(q_tokens | d_tokens)
    return overlap / union if union > 0 else 0.0


def _fake_rerank_prob(query: str, doc: str) -> float:
    q_tokens = _tokenize(query)
    d_tokens = _tokenize(doc)
    if not q_tokens or not d_tokens:
        return 0.0
    q_set = set(q_tokens)
    d_set = set(d_tokens)

    # Token recall: fraction of query tokens found in the document
    recall = len(q_set & d_set) / len(q_set)

    # Precision: avoids rewarding very long, padded documents
    precision = len(q_set & d_set) / len(d_set) if d_set else 0.0

    # Harmonic mean (F1) of recall and precision for a balanced signal
    f1 = (2 * recall * precision / (recall + precision)) if (recall + precision) > 0 else 0.0

    # Bigram bonus for phrase-level matching
    q_bi = set(zip(q_tokens, q_tokens[1:]))
    d_bi = set(zip(d_tokens, d_tokens[1:]))
    bi_bonus = (len(q_bi & d_bi) / len(q_bi)) if q_bi else 0.0

    # Weighted combination: recall matters most, then F1, then bigram bonus
    raw = 0.5 * recall + 0.3 * f1 + 0.2 * bi_bonus

    # Scale up so a decent-match candidate lands above 0.5; cap at 1.0
    scaled = min(raw * 1.4, 1.0)
    return round(max(0.0, scaled), 4)


def _get_qwen_models(tier: str) -> Dict[str, Any]:
    """Load and cache Qwen3-Embedding + Qwen3-Reranker models for the given tier."""
    if tier not in MODEL_TIER_MAP:
        raise ValueError(f"Invalid MODEL_TIER '{tier}'. Choose from {list(MODEL_TIER_MAP)}")
    if tier in _qwen_cache:
        return _qwen_cache[tier]

    embed_id, rerank_id = MODEL_TIER_MAP[tier]
    try:
        import torch
        from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        # CPU inference must use float32; float16 is only safe on CUDA
        dtype = torch.float16 if device == "cuda" else torch.float32

        # Embedding model — left-padding required by Qwen3-Embedding
        emb_tok = AutoTokenizer.from_pretrained(embed_id, padding_side="left")
        emb_model = AutoModel.from_pretrained(embed_id, dtype=dtype).to(device).eval()

        # Reranker model — left-padding required by Qwen3-Reranker
        rerank_tok = AutoTokenizer.from_pretrained(rerank_id, padding_side="left")
        rerank_model = (
            AutoModelForCausalLM.from_pretrained(rerank_id, dtype=dtype).to(device).eval()
        )

        # Pre-compute reranker prefix/suffix token ids (official Qwen3 pattern)
        _prefix = (
            "<|im_start|>system\n"
            'Judge whether the Document meets the requirements based on the Query and the Instruct provided. '
            'Note that the answer can only be "yes" or "no".<|im_end|>\n'
            "<|im_start|>user\n"
        )
        _suffix = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        prefix_tokens = rerank_tok.encode(_prefix, add_special_tokens=False)
        suffix_tokens = rerank_tok.encode(_suffix, add_special_tokens=False)
        token_false_id = rerank_tok.convert_tokens_to_ids("no")
        token_true_id = rerank_tok.convert_tokens_to_ids("yes")

    except Exception as exc:
        raise RuntimeError(
            f"Failed to load Qwen models for tier '{tier}' ({embed_id}, {rerank_id}): {exc}"
        ) from exc

    bundle = {
        "embed_id": embed_id,
        "rerank_id": rerank_id,
        "device": device,
        "emb_tok": emb_tok,
        "emb_model": emb_model,
        "rerank_tok": rerank_tok,
        "rerank_model": rerank_model,
        "prefix_tokens": prefix_tokens,
        "suffix_tokens": suffix_tokens,
        "token_false_id": token_false_id,
        "token_true_id": token_true_id,
    }
    _qwen_cache[tier] = bundle
    return bundle


def _qwen_encode_texts(texts: List[str], bundle: Dict[str, Any]) -> np.ndarray:
    """Encode texts with Qwen3-Embedding using the official last-token-pool approach."""
    import torch
    import torch.nn.functional as F

    tok = bundle["emb_tok"]
    model = bundle["emb_model"]
    # max_length=8192 per official docs; truncate to 128 on CPU — resume bullets
    # and JD requirement lines are almost never longer than 50 tokens, so 128
    # gives plenty of headroom while cutting attention cost by ~16× vs 512.
    max_len = 128 if bundle["device"] == "cpu" else 8192
    batch = tok(
        texts, padding=True, truncation=True, max_length=max_len, return_tensors="pt"
    ).to(bundle["device"])

    with torch.no_grad():
        outputs = model(**batch)
        attn = batch["attention_mask"]
        # Left-padded tokenizer: last token is always the real last token
        left_pad = (attn[:, -1].sum() == attn.shape[0])
        if left_pad:
            emb = outputs.last_hidden_state[:, -1]
        else:
            seq_len = attn.sum(dim=1) - 1
            batch_size = outputs.last_hidden_state.shape[0]
            emb = outputs.last_hidden_state[
                torch.arange(batch_size, device=attn.device), seq_len
            ]
        emb = F.normalize(emb, p=2, dim=1)
        return emb.cpu().numpy()   # return ndarray — matrix multiply is 100× faster than Python loop


def _qwen_rerank_probs(query: str, docs: List[str], bundle: Dict[str, Any]) -> List[float]:
    """Score query-document pairs with Qwen3-Reranker using the official prefix/suffix approach."""
    import torch

    tok = bundle["rerank_tok"]
    model = bundle["rerank_model"]
    prefix_tokens = bundle["prefix_tokens"]
    suffix_tokens = bundle["suffix_tokens"]
    token_true_id = bundle["token_true_id"]
    token_false_id = bundle["token_false_id"]

    # 256 is enough for a JD requirement + resume bullet on CPU (typically 30-60 tokens).
    # 8192 on GPU for long docs.
    max_length = 256 if bundle["device"] == "cpu" else 8192
    body_max = max_length - len(prefix_tokens) - len(suffix_tokens)

    # Build body strings: <Instruct>: ...\n<Query>: ...\n<Document>: ...
    bodies = [
        f"<Instruct>: {RERANK_INSTRUCT}\n<Query>: {query}\n<Document>: {doc}"
        for doc in docs
    ]

    # Tokenize bodies without special tokens, then sandwich with prefix/suffix
    body_enc = tok(
        bodies,
        padding=False,
        truncation=True,
        max_length=body_max,
        return_attention_mask=False,
        add_special_tokens=False,
    )
    combined_ids = [
        prefix_tokens + ids + suffix_tokens for ids in body_enc["input_ids"]
    ]

    # Pad the combined sequences — truncation already happened above
    padded = tok.pad(
        {"input_ids": combined_ids},
        padding=True,
        return_tensors="pt",
    )
    padded = {k: v.to(bundle["device"]) for k, v in padded.items()}

    with torch.no_grad():
        logits = model(**padded).logits[:, -1, :]
        true_logits = logits[:, token_true_id]
        false_logits = logits[:, token_false_id]
        stacked = torch.stack([false_logits, true_logits], dim=1)
        probs = torch.softmax(stacked, dim=1)[:, 1].tolist()
    return [round(float(p), 4) for p in probs]


def _qwen_rerank_probs_batched(
    queries: List[str], docs_per_query: List[List[str]], bundle: Dict[str, Any]
) -> List[List[float]]:
    """Rerank all (query, doc) pairs using small CPU-safe micro-batches.

    The reranker lm_head produces logits of shape (batch, seq, vocab_size).
    On CPU a large batch × long sequence × 150k vocab blows RAM instantly.
    We process CHUNK_SIZE pairs at a time to keep peak memory under ~1 GB.

    queries         — one entry per JD requirement
    docs_per_query  — parallel list; docs_per_query[i] are the top-K docs for queries[i]
    Returns a parallel list of probability lists.
    """
    import torch

    tok = bundle["rerank_tok"]
    model = bundle["rerank_model"]
    prefix_tokens = bundle["prefix_tokens"]
    suffix_tokens = bundle["suffix_tokens"]
    token_true_id = bundle["token_true_id"]
    token_false_id = bundle["token_false_id"]

    max_length = 512 if bundle["device"] == "cpu" else 8192
    body_max = max_length - len(prefix_tokens) - len(suffix_tokens)

    # On CPU, each pair at 512 tokens × float32 × 151k vocab ≈ 300 MB.
    # Chunk size 2 keeps peak RSS comfortably under 2 GB.
    CHUNK_SIZE = 2 if bundle["device"] == "cpu" else 20

    # Flatten all (query, doc) pairs; remember slice boundaries to un-flatten later
    flat_bodies: List[str] = []
    slices: List[Tuple[int, int]] = []
    for query, docs in zip(queries, docs_per_query):
        start = len(flat_bodies)
        for doc in docs:
            flat_bodies.append(
                f"<Instruct>: {RERANK_INSTRUCT}\n<Query>: {query}\n<Document>: {doc}"
            )
        slices.append((start, len(flat_bodies)))

    if not flat_bodies:
        return [[] for _ in queries]

    # Tokenise all bodies at once (no padding yet — just ids)
    body_enc = tok(
        flat_bodies,
        padding=False,
        truncation=True,
        max_length=body_max,
        return_attention_mask=False,
        add_special_tokens=False,
    )
    combined_ids = [
        prefix_tokens + ids + suffix_tokens for ids in body_enc["input_ids"]
    ]

    # Run forward pass in small chunks to avoid OOM on CPU
    flat_probs: List[float] = []
    for i in range(0, len(combined_ids), CHUNK_SIZE):
        chunk = combined_ids[i : i + CHUNK_SIZE]
        padded = tok.pad({"input_ids": chunk}, padding=True, return_tensors="pt")
        padded = {k: v.to(bundle["device"]) for k, v in padded.items()}
        with torch.no_grad():
            logits = model(**padded).logits[:, -1, :]
            true_l = logits[:, token_true_id]
            false_l = logits[:, token_false_id]
            stacked = torch.stack([false_l, true_l], dim=1)
            probs = torch.softmax(stacked, dim=1)[:, 1].tolist()
        flat_probs.extend(probs)

    return [
        [round(float(p), 4) for p in flat_probs[s:e]]
        for s, e in slices
    ]


def _get_sbert_models() -> Dict[str, Any]:
    """Load and cache the BGE bi-encoder + cross-encoder for CPU scoring."""
    if _sbert_cache:
        return _sbert_cache

    try:
        from sentence_transformers import CrossEncoder, SentenceTransformer

        # BGE embedding and reranking models, running locally on CPU.
        # NOTE: CrossEncoder.predict() in sentence-transformers 2.7.0 applies its
        # default Sigmoid activation automatically, so the returned scores are
        # ALREADY in the 0-1 range. We must not apply another sigmoid on top.
        bi = SentenceTransformer(settings.SBERT_EMBEDDING_MODEL, device="cpu")
        ce = CrossEncoder(settings.SBERT_RERANKER_MODEL, max_length=512, device="cpu")
    except Exception as exc:
        raise RuntimeError(f"Failed to load SBERT models: {exc}") from exc

    _sbert_cache["bi"] = bi
    _sbert_cache["ce"] = ce
    return _sbert_cache


def _sbert_encode_texts(texts: List[str], bundle: Dict[str, Any]) -> List[List[float]]:
    """Batch-encode texts with the bi-encoder; returns list of embedding vectors."""
    embeddings = bundle["bi"].encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()


def _sbert_rerank_probs(query: str, docs: List[str], bundle: Dict[str, Any]) -> List[float]:
    """Score query-doc pairs with the BGE cross-encoder.

    CrossEncoder.predict() applies its default Sigmoid activation, so the
    returned scores are ALREADY in the 0-1 range. No extra sigmoid here —
    applying one would double-squash every score into the 0.50-0.70 band.
    """
    pairs = [[query, doc] for doc in docs]
    probs = bundle["ce"].predict(pairs)
    return [round(float(p), 4) for p in probs]


def _get_or_compute_requirement_reps(
    jd_text: str,
    requirements: List[str],
    backend: str,
    model_id: str,
    bundle: Optional[Dict[str, Any]],
    db: Optional[Session],
    job_id: Optional[int],
) -> tuple[List[Any], bool]:
    """Return cached or freshly computed requirement representations for a job."""
    jd_hash = hashlib.sha256(
        json.dumps(
            requirements,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()

    if db is not None and job_id is not None:
        cached = (
            db.query(JobRequirementCache)
            .filter(JobRequirementCache.job_id == job_id)
            .first()
        )
        if cached and cached.jd_hash == jd_hash and cached.model_name == model_id:
            try:
                return json.loads(cached.embeddings_json), True
            except Exception:
                pass

    if not requirements:
        reps: List[Any] = []
    elif backend == "qwen" and bundle is not None:
        q_texts = [f"Instruct: {EMBED_INSTRUCT}\nQuery:{req}" for req in requirements]
        reps = _qwen_encode_texts(q_texts, bundle).tolist()   # ndarray -> list for JSON
    elif backend == "sbert" and bundle is not None:
        reps = _sbert_encode_texts(requirements, bundle)
    else:
        reps = [sorted(set(_tokenize(req))) for req in requirements]

    if db is not None and job_id is not None:
        existing = (
            db.query(JobRequirementCache)
            .filter(JobRequirementCache.job_id == job_id)
            .first()
        )
        req_json = json.dumps(requirements)
        emb_json = json.dumps(reps)
        if existing:
            existing.jd_hash = jd_hash
            existing.model_name = model_id
            existing.requirements_json = req_json
            existing.embeddings_json = emb_json
            existing.updated_at = utcnow()
            db.add(existing)
        else:
            db.add(
                JobRequirementCache(
                    job_id=job_id,
                    jd_hash=jd_hash,
                    model_name=model_id,
                    requirements_json=req_json,
                    embeddings_json=emb_json,
                    updated_at=utcnow(),
                )
            )
        db.commit()

    return reps, False


def classify_requirement_label(score: float, strong_threshold: float, partial_threshold: float) -> str:
    if score >= strong_threshold:
        return "strong"
    if score >= partial_threshold:
        return "partial"
    return "gap"


# ------------------------------------------------------------------ #
# Requirement-level components                                        #
# ------------------------------------------------------------------ #

def _calibrate_embedding_sim(sim: float) -> float:
    """Map raw BGE cosine similarity onto a 0-1 evidence scale.

    BGE cosine between short topically-related lines clusters around 0.55-0.70
    while near-paraphrases land 0.85+. Linear calibration between those anchors
    makes the embedding component comparable to the reranker's 0-1 output.
    """
    return float(np.clip((sim - 0.55) / (0.90 - 0.55), 0.0, 1.0))


from functools import lru_cache


@lru_cache(maxsize=512)
def _term_regex_cached(term: str) -> "re.Pattern":
    """Compiled boundary-aware regex for a skill/alias term (memoised)."""
    return _build_term_regex(term)


def _term_found_in_text(term: str, text: str, lexicon: Dict[str, List[str]]) -> bool:
    """Check a canonical skill (plus lexicon + practical aliases) appears in text."""
    canonical = canonicalize_skill(term, lexicon)
    terms = [canonical] + lexicon.get(canonical, []) + PRACTICAL_ALIASES.get(canonical, [])
    for t in terms:
        if t and _term_regex_cached(t).search(text):
            return True
    return False


def _requirement_skill_component(
    requirement: str,
    resume_text: str,
    lexicon: Dict[str, List[str]],
    resume_lines=None,
    relationships=None,
    evidence_cache=None,
) -> Optional[float]:

    if not requirement.strip():
        return None

    if resume_lines is None:
        resume_lines = _parse_resume_lines(
            resume_text
        )

    if relationships is None:
        relationships = load_skill_relationships()

    if evidence_cache is None:
        evidence_cache = {}

    alternatives = re.split(
        r"\s+\bor\b\s+|\s+/\s+",
        requirement,
        flags=re.IGNORECASE,
    )

    alternative_scores = []

    for alternative in alternatives:

        detected_skills = extract_skills_from_text(
            alternative,
            lexicon=lexicon,
        )

        if not detected_skills:
            continue

        canonical_skills = list(
            dict.fromkeys(
                canonicalize_skill(skill, lexicon)
                for skill in detected_skills
            )
        )

        skill_scores = []

        for skill in canonical_skills:

            evidence = evaluate_skill_evidence(
                skill=skill,
                resume_text=resume_text,
                lexicon=lexicon,
                resume_lines=resume_lines,
                relationships=relationships,
                evidence_cache=evidence_cache,
            )

            score = float(
                evidence.get("score", 0.0)
            )

            score = max(
                0.0,
                min(1.0, score),
            )

            skill_scores.append(score)

        if skill_scores:

            alternative_score = _balanced_and(skill_scores)

            alternative_scores.append(
                alternative_score
            )

    if not alternative_scores:
        return None

    return round(
        max(alternative_scores),
        4,
    )

# ------------------------------------------------------------------ #
# Candidate profile + factor computation                              #
# ------------------------------------------------------------------ #

EXPERIENCE_SECTIONS = {
    "experience",
    "work experience",
    "professional experience",
    "employment",
    "work history",
    "internship",
    "internships",
    "internship experience",
}

MONTH_NAMES = {
    name: i
    for i, name in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"],
        start=1
    )
}


def _total_experience_years(text: str) -> float:
    """Estimate experience duration without double-counting overlaps."""

    text = text or ""
    now = datetime.now()
    current_month = now.year * 12 + now.month - 1

    month_pattern = (
        r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|"
        r"Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
        r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
        r"Nov(?:ember)?|Dec(?:ember)?"
    )

    date_pattern = (
        rf"(?:(?:{month_pattern})\.?\s+)?(?:19|20)\d{{2}}"
    )

    range_pattern = re.compile(
        rf"(?<!\w)({date_pattern})\s*"
        rf"(?:[-\u2013\u2014]|\bto\b)\s*"
        rf"({date_pattern}|present|current|now)(?!\w)",
        re.IGNORECASE,
    )

    def parse_date(value, is_end=False):
        value = value.strip().lower()

        if value in {"present", "current", "now"}:
            return current_month + 1

        year_match = re.search(r"(?:19|20)\d{2}", value)

        if not year_match:
            return None

        year = int(year_match.group())

        month_match = re.match(
            rf"({month_pattern})", value, re.IGNORECASE
        )

        if month_match:
            month = MONTH_NAMES[month_match.group()[:3].lower()]
            return year * 12 + month - 1 + int(is_end)

        return year * 12

    intervals = []

    for match in range_pattern.finditer(text):
        begin = parse_date(match.group(1))
        finish = parse_date(match.group(2), is_end=True)

        if begin is None or finish is None:
            continue

        finish = min(finish, current_month + 1)

        if begin >= finish:
            continue

        intervals.append((begin, finish))

    merged = []

    for begin, finish in sorted(intervals):
        if merged and begin <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], finish)
        else:
            merged.append([begin, finish])

    total_months = sum(
        finish - begin for begin, finish in merged
    )

    # Explicit duration is a fallback when dates are unavailable.
    explicit_years = [
        float(x)
        for x in re.findall(
            r"(\d{1,2}(?:\.\d+)?)\s*\+?\s*years?"
            r"(?:\s+of)?\s+"
            r"(?:(?:professional|work|relevant|industry)\s+)?"
            r"experience\b",
            text,
            re.IGNORECASE,
        )
    ]

    explicit_months = [
        int(x)
        for x in re.findall(
            r"(\d{1,2})\s+months?"
            r"(?:\s+of)?\s+"
            r"(?:(?:work|professional|internship)\s+)?"
            r"experience\b",
            text,
            re.IGNORECASE,
        )
    ]

    if total_months:
        return round(total_months / 12.0, 4)

    return round(
        max(
            max(explicit_years, default=0.0),
            max(explicit_months, default=0) / 12.0,
        ),
        4,
    )




EXPERIENCE_DURATION_RE = re.compile(
    r"(?<![\w.])"
    r"(\d{1,2}(?:\.\d+)?)"
    r"(?:\s*(?:-|\u2013|\u2014|to)\s*\d{1,2}(?:\.\d+)?)?"
    r"\s*\+?\s*(years?|months?)\b",
    re.IGNORECASE,
)


def _required_experience_years(requirement):

    if not re.search(
        r"\bexperience\b",
        requirement or "",
        re.IGNORECASE,
    ):
        return None

    match = EXPERIENCE_DURATION_RE.search(
        requirement
    )

    if not match:
        return None

    value = float(match.group(1))

    if match.group(2).lower().startswith("month"):
        value /= 12.0

    return value if value > 0 else None


def _structured_experience(
    requirement,
    resume_text,
    jd_text,
    lexicon,
    relationships,
):
    required = _required_experience_years(
        requirement
    )

    if required is None:
        return None

    employment = [
        row
        for row in _parse_resume_lines(resume_text or "")
        if row["section"].lower() in EXPERIENCE_SECTIONS
    ]

    date_range = re.compile(
        r"(?:19|20)\d{2}\s*"
        r"(?:[-\u2013\u2014]|\bto\b)\s*"
        r"(?:(?:[A-Za-z]+\.?\s+)?"
        r"(?:19|20)\d{2}|present|current|now)",
        re.IGNORECASE,
    )

    blocks = []
    current = []

    for row in employment:

        if date_range.search(row["text"]):

            if current:
                blocks.append(current)

            current = [row]

        else:
            current.append(row)

    if current:
        blocks.append(current)

    specific = extract_skills_from_text(
        requirement,
        lexicon=lexicon,
    )

    targets = specific or extract_skills_from_text(
        jd_text,
        lexicon=lexicon,
    )

    targets = list(dict.fromkeys(
        canonicalize_skill(skill, lexicon)
        for skill in targets
    ))

    supported_dates = []
    supporting_lines = []
    best_relevance = 0.0

    for block in blocks:

        text = "\n".join(
            row["text"] for row in block
        )

        date_lines = [
            row["text"]
            for row in block
            if date_range.search(row["text"])
        ]

        if not date_lines or not targets:
            continue

        values = []
        evidence = []
        cache = {}

        for skill in targets:

            item = evaluate_skill_evidence(
                skill=skill,
                resume_text=text,
                lexicon=lexicon,
                resume_lines=block,
                relationships=relationships,
                evidence_cache=cache,
            )

            value = 0.0

            if item.get("context_type") in {
                "practical_evidence",
                "experience_or_project",
            }:
                value = max(
                    0.0,
                    min(
                        1.0,
                        float(item.get("score", 0.0)),
                    ),
                )

            values.append(value)

            if (
                value >= 0.65
                and item.get("evidence")
            ):
                evidence.append(
                    str(item["evidence"])
                )

        if not evidence:
            continue

        if specific:
            relevance = _requirement_skill_component(
                requirement,
                text,
                lexicon,
                resume_lines=block,
                relationships=relationships,
                evidence_cache=cache,
            ) or 0.0
        else:
            relevance = sum(values) / len(values)

        if relevance <= 0.0:
            continue

        supported_dates.extend(date_lines)
        supporting_lines.extend(date_lines)
        supporting_lines.extend(evidence)

        best_relevance = max(
            best_relevance,
            relevance,
        )

    # Existing calculator merges overlapping intervals.
    years = _total_experience_years(
        "\n".join(supported_dates)
    )

    duration_ratio = min(
        years / required,
        1.0,
    )

    score = duration_ratio * best_relevance

    return {
        "score": round(score, 4),
        "required_years": required,
        "documented_years": years,
        "relevance": round(best_relevance, 4),
        "duration_ratio": round(duration_ratio, 4),
        "evidence": list(dict.fromkeys(
            supporting_lines
        )),
    }


def detect_candidate_profile(resume_text: str) -> str:
    """Estimate candidate seniority using employment evidence only."""

    parsed = _parse_resume_lines(resume_text or "")

    experience = [
        row["text"]
        for row in parsed
        if row["section"].lower() in EXPERIENCE_SECTIONS
    ]

    experience_text = "\n".join(experience)
    years = _total_experience_years(experience_text)

    if years >= 3:
        return "experienced"

    if years >= 1:
        return "fresher"

    return "internship"


JD_INTERN_RE = re.compile(r"\b(intern(ship)?s?|trainee|stipend)\b", re.IGNORECASE)
JD_JUNIOR_RE = re.compile(r"\b(junior|entry[- ]level|fresher|graduate role|associate)\b", re.IGNORECASE)


def detect_jd_profile(jd_text: str) -> str:
    """Select the scoring profile from the JD wording, never the candidate.

    Internship / entry-level JDs shift weight toward projects and coursework;
    everything else (including unmarked technical JDs) uses the technical
    profile: practical 40 / skills 30 / semantic 15 / projects 10 / edu 3 / certs 2.
    """
    text = jd_text or ""
    if JD_INTERN_RE.search(text):
        return "internship"
    if JD_JUNIOR_RE.search(text):
        return "fresher"
    return "experienced"


SKILLS_SECTION_RE = re.compile(r"^\s*(?:technical\s+)?skills\s*:?\s*$", re.IGNORECASE)
FOLLOWING_HEADER_RE = re.compile(
    r"^\s*(experience|work experience|employment|projects|education|certifications|"
    r"achievements|publications|summary|profile|objective)\s*:?\s*$",
    re.IGNORECASE,
)


def _strip_skills_section(resume_text: str) -> str:
    """Remove the keyword-list Skills section so skill credit requires evidence.

    A skill named only in a comma-separated skills list is unsupported claim;
    requirement-skill matching therefore runs against experience, projects,
    education and summary lines only. Keyword stuffing gets no credit.
    """
    kept: List[str] = []
    in_skills = False
    for raw in (resume_text or "").splitlines():
        line = raw.strip()
        if SKILLS_SECTION_RE.match(line):
            in_skills = True
            continue
        if in_skills and line and FOLLOWING_HEADER_RE.match(line):
            in_skills = False
        if not (in_skills and line):
            kept.append(raw)
    return "\n".join(kept)


def _compute_factors(
    masked_resume: str,
    resume_lines: List[Dict[str, str]],
    semantic_relevance: float,
    skill_cov: float,
    lexicon: Dict[str, List[str]],
    jd_text: str = "",
    job_skills: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, float]:
    """Evaluate job-relevant evidence in experience and project sections."""
    text = masked_resume or ""
    requirements = split_jd_requirements(jd_text)
    requirements = [r for r in requirements if extract_skills_from_text(r, lexicon=lexicon)]
    if not requirements:
        requirements = [str(x.get("skill_name", "")) for x in (job_skills or []) if x.get("skill_name")]
    parsed = _parse_resume_lines(text)
    relationships = load_skill_relationships()
    experience_sections = {"experience", "work experience", "professional experience", "employment", "work history", "internship", "internships", "internship experience"}
    project_sections = {"projects", "personal projects", "academic projects", "technical projects", "professional projects", "research projects"}
    experience = [x for x in parsed if x["section"].lower() in experience_sections]
    projects = [x for x in parsed if x["section"].lower() in project_sections]

    def section_score(lines, target):
        if not lines or not requirements:
            return 0.0, 0.0
        section_text = "\n".join(x["text"] for x in lines)
        cache = {}
        scores = []
        evidence = set()
        for requirement in requirements:
            # Preserve OR alternatives rather than treating every tool as mandatory.
            alternatives = re.split(r"\s+or\s+|\s+/\s+", requirement, flags=re.I)
            options = []
            for alternative in alternatives:
                skills = extract_skills_from_text(alternative, lexicon=lexicon)
                values = []
                supporting = set()
                for skill in skills:
                    item = evaluate_skill_evidence(skill=skill, resume_text=section_text, lexicon=lexicon, resume_lines=lines, relationships=relationships, evidence_cache=cache)
                    value = float(item.get("score", 0.0)) if item.get("context_type") in {"practical_evidence", "experience_or_project"} else 0.0
                    values.append(max(0.0, min(1.0, value)))
                    if value >= 0.65 and item.get("evidence"):
                        supporting.add(item["evidence"].strip().lower())
                if values:
                    options.append((_balanced_and(values), supporting))
            if options:
                best, supporting = max(options, key=lambda x: x[0])
                scores.append(best)
                if best > 0:
                    evidence.update(supporting)
        return (sum(scores) / len(scores) if scores else 0.0), min(len(evidence) / target, 1.0)

    exp_cov, exp_strength = section_score(experience, 5.0)
    proj_cov, proj_strength = section_score(projects, 3.0)
    required_years = max(
        (
            _required_experience_years(req) or 0.0
            for req in split_jd_requirements(jd_text)
        ),
        default=0.0,
    )
    practical = 0.80 * exp_cov + 0.20 * exp_strength

    duration_requirements = [
        req
        for req in split_jd_requirements(jd_text)
        if _required_experience_years(req) is not None
    ]

    if required_years and duration_requirements:

        duration_results = [
            _structured_experience(
                req,
                text,
                jd_text,
                lexicon,
                relationships,
            )
            for req in duration_requirements
        ]

        duration_ratios = [
            item["duration_ratio"]
            for item in duration_results
            if item is not None
        ]

        duration_ratio = min(
            duration_ratios,
            default=0.0,
        )

        # Preserve some credit for demonstrated skills,
        # while making duration materially important.
        practical *= 0.40 + 0.60 * duration_ratio
    project_score = 0.80 * proj_cov + 0.20 * proj_strength
    certs = len(set(m.group(0).lower() for m in CERT_RE.finditer(text)))
    return {
        "technical_skills": float(skill_cov),
        "semantic_relevance": float(semantic_relevance),
        "practical_experience": round(practical * 100, 2),
        "projects": round(project_score * 100, 2),
        "education": 100.0 if DEGREE_RE.search(text) else 0.0,
        "certifications": min(certs / 2.0, 1.0) * 100,
    }


JD_DEGREE_RE = re.compile(r"\b(degree|b\.?tech|bachelor|master|education|graduate|diploma|m\.?tech|ph\.?d)\b", re.I)
JD_CERT_RE = re.compile(r"\b(certificates?|certified|certifications?)\b", re.I)
JD_PROJECT_RE = re.compile(r"\b((?:personal|academic|technical|hands-on|capstone|demonstrated) projects?|portfolio|project experience|project work|open.source contributions?)\b", re.I)
JD_EXPERIENCE_RE = re.compile(r"\b(experience|experienced|hands.on|previous employment|proven track record)\b", re.I)


def _jd_relevant_factors(jd_text: str, profile: Optional[str] = None) -> set:
    text = jd_text or ""
    profile = profile or detect_jd_profile(text)
    relevant = {"technical_skills", "semantic_relevance"}
    if profile == "experienced" or JD_EXPERIENCE_RE.search(text) or YEARS_RE.search(text):
        relevant.add("practical_experience")
    if profile in {"internship", "fresher"} or JD_PROJECT_RE.search(text):
        relevant.add("projects")
    if JD_DEGREE_RE.search(text):
        relevant.add("education")
    if JD_CERT_RE.search(text):
        relevant.add("certifications")
    return relevant


def _effective_profile_weights(weights: Dict[str, float], relevant: set) -> Dict[str, float]:
    active = {k: max(0.0, float(v)) if k in relevant else 0.0 for k, v in weights.items()}
    total = sum(active.values())
    return {k: round(v / total * 100, 2) if total else 0.0 for k, v in active.items()}


def _blend_overall(
    factors: Dict[str, float],
    weights: Dict[str, float],
    relevant: Optional[set] = None,
) -> float:
    """Weighted mean over JD-relevant factors.

    JD-irrelevant factors are excluded and their weight redistributed
    proportionally. A JD-relevant factor with no evidence keeps its weight
    and scores zero — missing evidence is an honest penalty, never a
    redistribution, so candidates cannot gain by omitting weak areas.
    """
    if relevant is None:
        relevant = set(factors.keys())
    active = {k for k in factors if k in relevant and weights.get(k, 0) > 0}
    total_w = sum(weights[k] for k in active)
    if total_w <= 0:
        return 0.0
    return round(sum(weights[k] * factors[k] for k in active) / total_w, 2)


def _filter_requirement_evidence(requirement, paired, backend, lexicon, relationships):
    """Keep line-specific skill evidence or sufficiently strong semantic evidence.

    Thresholds are provisional display heuristics, not calibrated probabilities.
    The fake backend uses lexical overlap and must not reward generic words alone.
    """
    required = extract_skills_from_text(requirement, lexicon=lexicon)
    generic = {"using", "use", "develop", "developed", "build", "built",
               "manage", "managed", "work", "working", "strong", "good",
               "knowledge", "understanding", "skills", "ability", "including",
               "support", "services", "applications", "systems"}
    query_terms = set(_tokenize(requirement)) - generic
    kept = []
    for item in paired:
        text = item["text"]
        line = {"section": item["section"].lower(), "text": text}
        local_skill = _requirement_skill_component(
            requirement, text, lexicon, resume_lines=[line],
            relationships=relationships, evidence_cache={},
        ) if required else None
        # Preserve aliases and related practical evidence even when the
        # neural reranker assigns a low score (e.g. EKS for AWS).
        if local_skill is not None and local_skill >= 0.25:
            kept.append(item)
            continue
        rerank = float(item["rerank_probability"])
        similarity = float(item["embedding_similarity"])
        overlap = query_terms & (set(_tokenize(text)) - generic)
        if backend == "fake":
            # For recognized skills, lexical similarity alone is insufficient.
            accept = not required and bool(overlap) and rerank >= 0.35 and similarity >= 0.15
        else:
            # Strong semantic evidence can cover requirements outside the lexicon.
            accept = rerank >= (0.85 if required else 0.60) and _calibrate_embedding_sim(similarity) >= 0.40
        if accept:
            kept.append(item)
    return kept


def score_candidate(
    masked_resume: str,
    jd_text: str,
    job_skills: List[Dict[str, Any]],
    runtime_cfg: Optional[Dict[str, Any]] = None,
    db: Optional[Session] = None,
    job_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Run two-stage (embed top-5 -> rerank) semantic + weighted skill scoring on masked text."""
    cfg = runtime_cfg or {}
    backend = str(cfg.get("scorer_backend", settings.SCORER_BACKEND)).lower()
    if backend not in {"sbert", "qwen", "fake"}:
        raise ValueError(f"Unsupported scorer backend: {backend}")
    tier = str(cfg.get("model_tier", settings.MODEL_TIER)).lower()
    sem_weight = float(cfg.get("semantic_weight", settings.SEMANTIC_WEIGHT))
    sk_weight = float(cfg.get("skill_weight", settings.SKILL_WEIGHT))
    strong_th = float(cfg.get("strong_threshold", settings.STRONG_THRESHOLD))
    partial_th = float(cfg.get("partial_threshold", settings.PARTIAL_THRESHOLD))
    mh_weight = float(cfg.get("must_have_weight", settings.MUST_HAVE_WEIGHT))
    nh_weight = float(cfg.get("nice_to_have_weight", settings.NICE_TO_HAVE_WEIGHT))
    lexicon = (
        cfg.get("skill_lexicon")
        or get_active_lexicon(db)
    )

    requirements = split_jd_requirements(jd_text)
    resume_lines = split_resume_section_lines(masked_resume)

    resume_lines = [
        line
        for line in resume_lines
        if line["section"].lower()
        not in {"skills", "technical skills"}
    ]

    # Deduplicate identical evidence within each section.
    unique_lines = {}

    for line in resume_lines:
        key = (
            line["section"].lower(),
            " ".join(line["text"].lower().split()),
        )
        unique_lines.setdefault(key, line)

    resume_lines = list(unique_lines.values())

    job_skills = _augment_job_skills(job_skills, requirements, lexicon) if cfg.get("augment_jd_skills", True) else (job_skills or [])
    skill_result = evaluate_skill_match(
        masked_resume,
        job_skills,
        lexicon=lexicon,
        must_have_weight=mh_weight,
        nice_to_have_weight=nh_weight,
    )

    if backend == "qwen":
        bundle = _get_qwen_models(tier)
        model_info = {
            "backend": "qwen",
            "tier": tier,
            "embedding_model": bundle["embed_id"],
            "reranker_model": bundle["rerank_id"],
        }
    elif backend == "sbert":
        bundle = _get_sbert_models()
        model_info = {
            "backend": "sbert",
            "tier": "cpu",
            "embedding_model": settings.SBERT_EMBEDDING_MODEL,
            "reranker_model": settings.SBERT_RERANKER_MODEL,
        }
    else:
        bundle = None
        model_info = {
            "backend": "fake",
            "tier": tier,
            "embedding_model": "fake-token-overlap",
            "reranker_model": "fake-token-reranker",
        }

    req_reps, cache_hit = _get_or_compute_requirement_reps(
        jd_text=jd_text,
        requirements=requirements,
        backend=backend,
        model_id=model_info["embedding_model"] + (
            "_normalized_v2" if backend == "sbert" else ""
        ),
        bundle=bundle,
        db=db,
        job_id=job_id,
    )

    doc_texts = [ln["tagged_text"] for ln in resume_lines]
    doc_embs = None

    if backend == "qwen" and bundle is not None and doc_texts and requirements:
        # Cache doc embeddings by resume hash — same CV won't be re-encoded
        doc_cache_key = hashlib.sha256(masked_resume.encode("utf-8")).hexdigest() + "_" + model_info["embedding_model"] + "_docs_v4_evidence"
        if doc_cache_key in _doc_emb_cache:
            doc_embs = _doc_emb_cache[doc_cache_key]
        else:
            # Encode requirements + resume lines in ONE batched call to halve
            # tokeniser + attention overhead vs two separate encode calls.
            doc_embs = _qwen_encode_texts(doc_texts, bundle)
            _doc_emb_cache[doc_cache_key] = doc_embs
            # Evict oldest entries if cache grows too large (> 50 resumes)
            if len(_doc_emb_cache) > 50:
                oldest = next(iter(_doc_emb_cache))
                del _doc_emb_cache[oldest]
    elif backend == "sbert" and bundle is not None and doc_texts and requirements:
        # Doc-embedding cache (same pattern as the qwen path): re-scoring the
        # same resume (batch re-analysis, re-application) skips re-encoding.
        doc_cache_key = hashlib.sha256(masked_resume.encode("utf-8")).hexdigest() + "_" + model_info["embedding_model"] + "_docs_v4_evidence"
        if doc_cache_key in _doc_emb_cache:
            doc_embs = _doc_emb_cache[doc_cache_key]
        else:
            doc_embs = np.array(_sbert_encode_texts(doc_texts, bundle))   # ndarray (D, dim)
            _doc_emb_cache[doc_cache_key] = doc_embs
            if len(_doc_emb_cache) > 50:
                oldest = next(iter(_doc_emb_cache))
                del _doc_emb_cache[oldest]

    # ------------------------------------------------------------------ #
    # Stage 1: batch cosine similarity — req_matrix @ doc_matrix.T        #
    # One NumPy matmul replaces N×D Python inner-product loops.           #
    # ------------------------------------------------------------------ #
    sim_matrix = None   # shape (R, D)
    if doc_embs is not None and len(req_reps) > 0:
        req_matrix = np.array(req_reps)   # (R, dim)  — from cache or freshly computed
        sim_matrix = req_matrix @ doc_embs.T  # (R, D) — all cosine sims at once

    # ------------------------------------------------------------------ #
    # Stage 2: collect top-K doc indices per requirement                  #
    # CPU Qwen reranker: top-1 only (1 pair/req vs 5 = 5× fewer passes). #
    # GPU or sbert/fake: keep top-5 for richer evidence display.          #
    # ------------------------------------------------------------------ #
    top_k = 1 if (backend == "qwen" and bundle is not None and bundle["device"] == "cpu") else 5
    bm25_index = _bm25_index(doc_texts)
    top_indices_per_req: List[List[int]] = []
    top_docs_per_req: List[List[str]] = []

    for req_idx, req in enumerate(requirements):
        if not resume_lines:
            top_indices_per_req.append([])
            top_docs_per_req.append([])
            continue

        if sim_matrix is not None:
            emb_sims_arr = sim_matrix[req_idx]
            ranked_indices = list(
                np.argsort(emb_sims_arr)[::-1][:top_k].astype(int)
            )
        else:
            q_tokens = set(req_reps[req_idx]) if req_reps else set()
            emb_sims_arr = np.array([_fake_embed_similarity(q_tokens, d) for d in doc_texts])
            ranked_indices = list(
                np.argsort(emb_sims_arr)[::-1][:top_k].astype(int)
            )

        ranked_indices = _hybrid_rank(req, emb_sims_arr, bm25_index, top_k)
        top_indices_per_req.append(ranked_indices)
        top_docs_per_req.append([doc_texts[i] for i in ranked_indices])

    # ------------------------------------------------------------------ #
    # Stage 3: batch rerank — single forward pass for all requirements    #
    # ------------------------------------------------------------------ #
    if backend == "qwen" and bundle is not None and requirements:
        all_rerank_probs = _qwen_rerank_probs_batched(
            requirements, top_docs_per_req, bundle
        )
    elif backend == "sbert" and bundle is not None and requirements:
        # BGE cross-encoder: flatten pairs, predict once, re-chunk.
        # predict() already returns sigmoid-normalised 0-1 scores — no extra sigmoid.
        flat_queries: List[str] = []
        flat_docs: List[str] = []
        slices: List[Tuple[int, int]] = []
        for req, docs in zip(requirements, top_docs_per_req):
            s = len(flat_queries)
            flat_queries.extend([req] * len(docs))
            flat_docs.extend(docs)
            slices.append((s, len(flat_queries)))
        pairs = [[q, d] for q, d in zip(flat_queries, flat_docs)]
        flat_probs = [float(p) for p in bundle["ce"].predict(pairs)] if pairs else []
        all_rerank_probs = [
            [round(p, 4) for p in flat_probs[s:e]]
            for s, e in slices
        ]
    else:
        all_rerank_probs = [
            [_fake_rerank_prob(req, d) for d in docs]
            for req, docs in zip(requirements, top_docs_per_req)
        ]

    # Prepare contextual evidence once per candidate.
    evidence_text = masked_resume
    contextual_resume_lines = [
        row
        for row in _parse_resume_lines(evidence_text)
        if row["section"].lower()
        not in {"skills", "technical skills"}
    ]
    skill_relationships = load_skill_relationships()
    contextual_evidence_cache = {}

    # ------------------------------------------------------------------ #
    # Build evidence list with blended per-requirement scores:            #
    #   20% reranker + 30% calibrated embedding + 50% skill match        #
    # ------------------------------------------------------------------ #
    _rw_cfg = cfg.get("requirement_weights") or {}
    req_weights = {
        "reranker": float(_rw_cfg.get("reranker", cfg.get("reranker_weight", DEFAULT_REQUIREMENT_WEIGHTS["reranker"]))),
        "embedding": float(_rw_cfg.get("embedding", cfg.get("embedding_weight", DEFAULT_REQUIREMENT_WEIGHTS["embedding"]))),
        "skills": float(_rw_cfg.get("skills", cfg.get("reqskill_weight", DEFAULT_REQUIREMENT_WEIGHTS["skills"]))),
    }
    _rw_total = req_weights["reranker"] + req_weights["embedding"] + req_weights["skills"]
    if _rw_total <= 0:
        req_weights = dict(DEFAULT_REQUIREMENT_WEIGHTS)
        _rw_total = 1.0

    requirement_evidence: List[Dict[str, Any]] = []
    req_scores: List[float] = []

    for req_idx, req in enumerate(requirements):
        if not resume_lines:
            requirement_evidence.append({"requirement": req, "score": 0.0, "label": "gap", "top_evidence": []})
            req_scores.append(0.0)
            continue

        structured = _structured_experience(
            req,
            masked_resume,
            jd_text,
            lexicon,
            skill_relationships,
        )

        if structured is not None:

            score = structured["score"]

            label = classify_requirement_label(
                score,
                strong_th,
                partial_th,
            )

            if (
                structured["duration_ratio"] < 1.0
                and label == "strong"
            ):
                label = "partial"

            if label == "gap" and score >= 0.25:
                label = "partial"

            req_scores.append(score)

            requirement_evidence.append({
                "requirement": req,
                "score": score,
                "label": label,
                "components": {
                    "reranker": 0.0,
                    "embedding": 0.0,
                    "skills": structured["relevance"],
                    "experience_duration":
                        structured["duration_ratio"],
                },
                "experience_details": structured,
                "top_evidence": [
                    {
                        "section": "Experience",
                        "text": text,
                        "embedding_similarity": 0.0,
                        "rerank_probability": 0.0,
                        "evidence_type":
                            "structured_experience",
                    }
                    for text in structured["evidence"][:5]
                ],
            })

            continue

        ranked_indices = top_indices_per_req[req_idx]
        rerank_probs = all_rerank_probs[req_idx] if req_idx < len(all_rerank_probs) else []

        if sim_matrix is not None:
            emb_sims_row = sim_matrix[req_idx]
        else:
            q_tokens = set(req_reps[req_idx]) if req_reps else set()
            emb_sims_row = np.array([_fake_embed_similarity(q_tokens, d) for d in doc_texts])

        paired = []
        for idx, r_prob in zip(ranked_indices, rerank_probs):
            paired.append(
                {
                    "section": resume_lines[idx]["section"],
                    "text": resume_lines[idx]["text"],
                    "embedding_similarity": round(float(emb_sims_row[idx]), 4),
                    "rerank_probability": round(r_prob, 4),
                }
            )
        paired.sort(key=lambda x: x["rerank_probability"], reverse=True)

        # Component 1: reranker (sigmoid already applied exactly once)
        rerank_component = max((p["rerank_probability"] for p in paired), default=0.0)
        # Component 2: calibrated best embedding similarity
        best_sim = max((float(emb_sims_row[i]) for i in ranked_indices), default=0.0)
        emb_component = best_sim if backend == "fake" else _calibrate_embedding_sim(best_sim)
        # Component 3: contextual skill evidence.
        skill_component = _requirement_skill_component(
            requirement=req,
            resume_text=evidence_text,
            lexicon=lexicon,
            resume_lines=contextual_resume_lines,
            relationships=skill_relationships,
            evidence_cache=contextual_evidence_cache,
        )
        active_weights = {k: max(0.0, v) for k, v in req_weights.items()}
        if skill_component is None:
            active_weights["skills"] = 0.0
            skill_component = 0.0
        active_total = sum(active_weights.values())
        if active_total <= 0:
            active_weights = {"reranker": 0.5, "embedding": 0.5, "skills": 0.0}
            active_total = 1.0
        blended = float(np.clip((
            active_weights["reranker"] * rerank_component
            + active_weights["embedding"] * emb_component
            + active_weights["skills"] * skill_component
        ) / active_total, 0.0, 1.0))

        # Preserve meaningful contextual partial evidence
        # even when a neural model assigns a low score.
        if active_weights["skills"] > 0:

            if skill_component >= 0.25:
                blended = max(
                    blended,
                    0.65 * skill_component,
                )

            # Neural similarity cannot establish a missing skill.
            if skill_component == 0.0:
                blended = min(blended, 0.20)

        # Partial AND coverage cannot be presented as a fully met requirement.
        label = classify_requirement_label(blended, strong_th, partial_th)
        if active_weights["skills"] > 0:
            if label == "strong" and skill_component < 0.65:
                label = "partial"
            elif (
                label == "gap"
                and skill_component >= 0.25
                and blended >= 0.15
            ):
                label = "partial"
        # Filter displayed evidence independently of the aggregate score.
        # Evaluate each line separately: a skill elsewhere in the resume
        # must not make an unrelated retrieved line appear relevant.
        paired = _filter_requirement_evidence(
            req, paired, backend, lexicon, skill_relationships,
        )
        req_scores.append(round(blended, 4))
        requirement_evidence.append(
            {
                "requirement": req,
                "score": round(blended, 4),
                "label": label,
                "components": {
                    "reranker": round(rerank_component, 4),
                    "embedding": round(emb_component, 4),
                    "skills": round(skill_component, 4),
                },
                "top_evidence": paired,
            }
        )

    semantic_score = round((sum(req_scores) / len(req_scores)) * 100.0, 2) if req_scores else 0.0
    skill_cov = float(skill_result["skill_coverage"])
    if not skill_result.get("total_required_skills", len(job_skills or [])):
        skill_cov = semantic_score

    # ------------------------------------------------------------------ #
    # JD-selected profile scoring (internship / fresher / technical)      #
    # ------------------------------------------------------------------ #
    profile = str(cfg.get("candidate_profile", "")).lower() or detect_jd_profile(jd_text)
    _pw_cfg = (cfg.get("profile_weights") or {}).get(profile) or {}
    profile_weights = dict(DEFAULT_PROFILE_WEIGHTS.get(profile, DEFAULT_PROFILE_WEIGHTS["experienced"]))
    profile_weights.update({k: float(v) for k, v in _pw_cfg.items() if k in profile_weights})

    factors = _compute_factors(masked_resume, resume_lines, semantic_score, skill_cov, lexicon, jd_text=jd_text, job_skills=job_skills)
    jd_relevant = _jd_relevant_factors(jd_text, profile)
    overall_score = _blend_overall(factors, profile_weights, jd_relevant)
    if not masked_resume.strip() or not jd_text.strip():
        overall_score = 0.0

    return {
        "scoring_version": "4.3-evidence",
        "overall_score": overall_score,
        "semantic_score": semantic_score,
        "skill_coverage": skill_cov,
        "must_have_coverage": float(skill_result["must_have_coverage"]),
        "must_have_ratio": skill_result["must_have_ratio"],
        "skill_breakdown": skill_result,
        "requirement_evidence": requirement_evidence,
        "model_names": model_info,
        "requirement_cache_hit": cache_hit,
        "candidate_profile": detect_candidate_profile(masked_resume),
        "jd_profile": profile,
        "profile_weights": profile_weights,
        "effective_profile_weights": _effective_profile_weights(profile_weights, jd_relevant),
        "jd_relevant_factors": sorted(jd_relevant),
        "excluded_factors": sorted(set(profile_weights) - jd_relevant),
        "weighted_must_have_coverage": float(skill_result.get("weighted_must_have_coverage", skill_result["must_have_coverage"])),
        "factors": factors,
    }
