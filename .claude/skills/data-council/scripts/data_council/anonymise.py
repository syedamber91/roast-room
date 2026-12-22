"""Anonymise answers for ranking. Each ranker sees the OTHER answers, per-ranker shuffled, labelled X1..Xn."""
import random


def rank_view(answers, ranker, seed):
    """answers: {model: text}. Returns (labelled list [(label, text)], label_map {label: model}). Ranker's own excluded."""
    others = sorted(m for m in answers if m != ranker)
    rng = random.Random(f"{seed}|{ranker}")
    rng.shuffle(others)
    labels = [f"X{i + 1}" for i in range(len(others))]
    return [(lab, answers[m]) for lab, m in zip(labels, others)], dict(zip(labels, others))


def chairman_view(answers, seed):
    """No model names. Labels A.. in a seeded order. Returns (list [(label, text)], label_map {label: model})."""
    models = sorted(answers)
    random.Random(f"{seed}|chair").shuffle(models)
    labels = [chr(65 + i) for i in range(len(models))]
    return [(lab, answers[m]) for lab, m in zip(labels, models)], dict(zip(labels, models))
