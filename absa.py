"""spaCy aspect discovery with aspect-conditioned DeBERTa polarity."""
from __future__ import annotations
import os
import re
import threading
from dataclasses import dataclass, field
from typing import Literal

MODEL_ID = "yangheng/deberta-v3-base-absa-v1.1"
PIPELINE_VERSION = "absa-spacy-deberta-v6-experimental"
_nlp = _classifier = None
_nlp_lock, _model_lock = threading.Lock(), threading.Lock()
Polarity = Literal["positive", "negative", "neutral", "unknown"]


@dataclass(frozen=True)
class Evidence:
    text: str
    polarity: Polarity
    start_char: int
    end_char: int


@dataclass(frozen=True)
class AspectResult:
    aspect: str
    mentions: tuple[str, ...]
    sentiment: str
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ABSAResult:
    aspects: tuple[AspectResult, ...]
    model_id: str = MODEL_ID
    pipeline_version: str = PIPELINE_VERSION
    status: str = "succeeded"


_GENERIC = {"product", "item", "thing", "device", "model", "review", "quality", "feature", "purchase", "experience", "package", "time", "times", "day", "days", "month", "year", "hour", "minute"}
_NORMALIZE = {"display": "screen", "touchpad": "trackpad", "customer service": "customer support"}
_NOMINAL_POS = {"NOUN", "PROPN"}
_POSSESSIVE = {"poss", "nmod:poss"}
_ANAPHORIC_PRONOUNS = {"it", "they", "this", "that"}
_CONTRAST_MARKERS = {"but", "however", "although", "though", "yet", "while"}
_HYPHENS = {"-", chr(0x2010), chr(0x2011), chr(0x2012), chr(0x2013), chr(0x2014)}


def _load_nlp():
    global _nlp
    if _nlp is None:
        with _nlp_lock:
            if _nlp is None:
                import spacy
                _nlp = spacy.load(os.getenv("REVIEWIQ_SPACY_MODEL", "en_core_web_sm"), disable=["ner"])
    return _nlp


def _load_classifier():
    global _classifier
    if _classifier is None:
        with _model_lock:
            if _classifier is None:
                import torch
                from transformers import AutoTokenizer, AutoModelForSequenceClassification
                revision = os.getenv("REVIEWIQ_DEBERTA_REVISION") or None
                local = os.getenv("REVIEWIQ_LOCAL_MODELS_ONLY", "false").lower() in {"true", "1"}
                tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision, local_files_only=local)
                model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID, revision=revision, local_files_only=local)
                model.eval()
                model.to(torch.device("cpu"))
                _classifier = (tokenizer, model, torch)
    return _classifier


def _token_key(tokens, text):
    selected = []
    tokens = list(tokens)
    has_hyphen = any(any(mark in token.text for mark in _HYPHENS) for token in tokens)
    for token in tokens:
        if token.dep_ in _POSSESSIVE or token.dep_ in {"det", "case", "nummod"}:
            continue
        if token.pos_ in _NOMINAL_POS or (token.pos_ in {"ADJ", "VERB"} and (token.dep_ == "compound" or has_hyphen)):
            doc = getattr(token, "doc", None)
            if doc is not None and getattr(token, "i", 0) > 0:
                previous_index = token.i - 1
                while previous_index >= 0 and doc[previous_index].pos_ == "PUNCT":
                    previous_index -= 1
                if previous_index >= 0 and doc[previous_index].pos_ == "NUM":
                    between = doc[previous_index + 1:token.i]
                    if any(any(mark in item.text for mark in _HYPHENS) for item in between):
                        continue
            selected.append(token)
    if not selected:
        return "", []
    parts = [selected[0].lemma_.casefold()]
    for previous, token in zip(selected, selected[1:]):
        gap = text[previous.idx + len(previous):token.idx]
        parts.append(("-" if any(mark in gap for mark in _HYPHENS) else " ") + token.lemma_.casefold())
    key = "".join(parts).strip(" -")
    return _NORMALIZE.get(key, key), selected


def _extract_from_doc(text, doc):
    by_key = {}
    for chunk in doc.noun_chunks:
        root = chunk.root
        chunk_tokens = list(chunk)
        # Some parser versions absorb a finite predicate into the preceding noun
        # chunk. If the nominal root has a nominal subject inside that span, retain
        # the subject NP and its compounds rather than turning the predicate into an aspect.
        nominal_subjects = [token for token in chunk_tokens if token.dep_ in {"nsubj", "nsubjpass"}
                            and token.pos_ in _NOMINAL_POS]
        if root.pos_ in _NOMINAL_POS and root.dep_ == "ROOT" and nominal_subjects:
            subject = nominal_subjects[0]
            chunk_tokens = [token for token in chunk_tokens
                            if token is subject or token.head is subject or
                            (token.dep_ in {"compound", "flat", "amod"} and token.head in nominal_subjects)]
            root = subject
        # When the root is a verb/adj but a nominal compound precedes it (e.g.
        # "charging port feels loose" where root=feels), use the rightmost
        # nominal token in the chunk as the root instead.
        if root.pos_ not in _NOMINAL_POS:
            nominal_in_chunk = [t for t in chunk_tokens if t.pos_ in _NOMINAL_POS
                                and t.lemma_.casefold() not in _GENERIC
                                and t.dep_ not in _POSSESSIVE]
            if nominal_in_chunk:
                root = nominal_in_chunk[-1]
            else:
                continue
        if root.lemma_.casefold() in _GENERIC or root.dep_ in _POSSESSIVE:
            continue
        key, selected = _token_key(chunk_tokens, text)
        if not key or key in _GENERIC or len(key.split()) > 5:
            continue
        start = min(token.idx for token in selected)
        end = max(token.idx + len(token) for token in selected)
        phrase = text[start:end].strip(" ,.!?;:")
        if phrase:
            by_key.setdefault(key, []).append((phrase, start, end))
    result = []
    for key, mentions in by_key.items():
        unique = []
        seen = set()
        for mention in mentions:
            if mention[1:] not in seen:
                unique.append(mention)
                seen.add(mention[1:])
        result.append((key, tuple(unique)))
    return result


def extract_aspects(text: str, nlp=None):
    """Discover noun-phrase aspects in one spaCy parse."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return []
    return _extract_from_doc(text, (nlp or _load_nlp())(text))


def classify_evidence(context: str, aspect: str):
    tokenizer, model, torch = _load_classifier()
    inputs = tokenizer(context, text_pair=aspect, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        logits = model(**inputs).logits[0]
    index = int(logits.argmax().item())
    raw = model.config.id2label[index].lower()
    label = raw.rsplit("_", 1)[-1]
    if label not in {"positive", "negative", "neutral"}:
        raise ValueError(f"unsupported model label {raw!r}")
    return label


def aggregate(labels):
    labels = set(labels)
    if "positive" in labels and "negative" in labels:
        return "mixed"
    for label in ("positive", "negative", "neutral"):
        if label in labels:
            return label
    return "unknown"


def _sentence_spans(text, doc):
    try:
        spans = [(sent.start_char, sent.end_char) for sent in doc.sents]
        if spans:
            return spans
    except (AttributeError, ValueError):
        pass
    spans = []
    start = 0
    # spaCy supplies production sentence spans; this decimal-safe fallback is for test NLPs.
    for match in re.finditer(r"(?<!\d)[.!?](?!\d)|(?<=[.!?])\s+(?=[A-Z])", text):
        end = match.start()
        if text[start:end].strip():
            spans.append((start, end))
        start = match.end()
    if text[start:].strip():
        spans.append((start, len(text)))
    return spans or [(0, len(text))]


def _clause_spans(text, start, end, doc):
    cuts = []
    try:
        tokens = [token for token in doc if start <= token.idx < end]
    except TypeError:
        tokens = []
    for token in tokens:
        token_end = token.idx + len(token)
        if token.text == ";" or token.text in _HYPHENS - {"-"}:
            cuts.append((token.idx, token_end, True))
        elif token.dep_ == "cc":
            coordinated_predicate = (getattr(token.head, "dep_", "") == "conj"
                                     and getattr(token.head, "pos_", "") in {"VERB", "AUX", "ADJ", "ADV"})
            if coordinated_predicate or token.text.casefold() in _CONTRAST_MARKERS:
                cuts.append((token.idx, token_end, True))
        elif token.dep_ == "mark" and (getattr(token.head, "dep_", "") in {"advcl", "ccomp"}
                                      or token.text.casefold() in _CONTRAST_MARKERS):
            cuts.append((token.idx, token_end, token.text.casefold() in _CONTRAST_MARKERS))
    bounds = []
    cursor = start
    inherit_next = False
    for left, right, may_inherit in sorted(cuts):
        if left > cursor:
            bounds.append((cursor, left, inherit_next))
        cursor = max(cursor, right)
        inherit_next = may_inherit
    if cursor < end:
        bounds.append((cursor, end, inherit_next))
    return bounds or [(start, end, False)]


def _trim_span(text, start, end):
    while start < end and text[start].isspace():
        start += 1
    while end > start and (text[end - 1].isspace() or text[end - 1] in ",;:" or text[end - 1] in _HYPHENS):
        end -= 1
    return start, end


def _has_anaphoric_pronoun(doc, start, end):
    try:
        return any(token.pos_ == "PRON" and token.text.casefold() in _ANAPHORIC_PRONOUNS
                   and token.dep_ in {"nsubj", "nsubjpass"}
                   for token in doc if start <= token.idx < end)
    except TypeError:
        return False


def _is_oblique_mention(doc, start, end):
    """Obliques and objects buried in subordinate clauses are contextual mentions."""
    try:
        heads = [token for token in doc if start <= token.idx < end
                 and token.dep_ not in {"compound", "amod", "det", "case"}]
        if not heads:
            return False
        head = heads[-1]
        # A subordinate or coordinated clause can express an opinion about its
        # own subject. An ancestor's dependency is not grounds to discard it.
        if head.dep_ in {"nsubj", "nsubjpass", "csubj"}:
            return False
        if head.dep_ in {"pobj", "obl", "npadvmod"}:
            return True
        governor = head.head
        seen = set()
        while governor is not head and governor not in seen:
            seen.add(governor)
            if governor.dep_ in {"advcl", "acl", "relcl", "ccomp", "xcomp", "pcomp"}:
                return True
            if governor.head is governor:
                break
            governor = governor.head
        return False
    except TypeError:
        return False


def analyze_absa(text: str, *, review_id=None, nlp=None, predictor=None):
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return ABSAResult(())
    doc = (nlp or _load_nlp())(text)
    extracted = _extract_from_doc(text, doc)
    if not extracted:
        return ABSAResult(())

    predict = predictor or classify_evidence
    collected = {key: [] for key, _ in extracted}
    mention_spans = [(start, end, key) for key, mentions in extracted for _, start, end in mentions]
    previous_aspects = []
    failed = False

    for sentence_start, sentence_end in _sentence_spans(text, doc):
        clauses = []
        for left, right, allow_ellipsis in _clause_spans(text, sentence_start, sentence_end, doc):
            left, right = _trim_span(text, left, right)
            if left < right:
                clauses.append((left, right, allow_ellipsis))
        prior_clause_aspects = []
        for left, right, allow_ellipsis in clauses:
            named = list(dict.fromkeys(
                key for start, end, key in mention_spans
                if left <= start < right and not _is_oblique_mention(doc, start, end)
            ))
            has_pronoun = _has_anaphoric_pronoun(doc, left, right)
            assigned = list(named)
            # Same-sentence ellipsis is safe only with one preceding aspect. Across
            # sentence boundaries require an explicit pronoun and a unique antecedent.
            # Conservatively abstain from inheritance when a new target is named.
            # Only grammatical subject pronouns establish continuation here.
            antecedents = prior_clause_aspects if prior_clause_aspects else (previous_aspects if has_pronoun else [])
            if not named and len(antecedents) == 1 and (has_pronoun or (allow_ellipsis and bool(prior_clause_aspects))):
                if antecedents[0] not in assigned:
                    assigned.append(antecedents[0])

            context = text[left:right]
            for key in assigned:
                try:
                    polarity = predict(context, key)
                except Exception:
                    polarity = "unknown"
                    failed = True
                evidence = Evidence(context, polarity, left, right)
                if evidence not in collected[key]:
                    collected[key].append(evidence)

            if named:
                prior_clause_aspects = named
                previous_aspects = named
            elif len(assigned) == 1:
                prior_clause_aspects = assigned
                previous_aspects = assigned
            elif assigned:
                prior_clause_aspects = []
                previous_aspects = []

    results = []
    for key, mentions in extracted:
        evidence = tuple(collected[key])
        if not evidence and all(_is_oblique_mention(doc, start, end) for _, start, end in mentions):
            continue
        results.append(AspectResult(key, tuple(item[0] for item in mentions),
                                    aggregate(item.polarity for item in evidence), evidence))
    return ABSAResult(tuple(results), status="partial" if failed else "succeeded")


def aspect_based_sentiment_improved(review):
    """Legacy dictionary adapter; detailed provenance is available via analyze_absa."""
    return {item.aspect: item.sentiment.capitalize() for item in analyze_absa(review).aspects}
