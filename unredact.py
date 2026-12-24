"""Puts the real values back into a model's reply, inside Dify.

Allius returns a map from each stand-in to the real value it replaced. The
reply is restored here from that map, so neither the reply nor the map is
sent back to Allius.
"""

import re

WORD = re.compile(r"^[^\W\d_]+(?:['-][^\W\d_]+)*$")


def _same_case(like: str, real: str) -> str:
    if like == like.lower() and like != like.upper():
        return real.lower()
    if like == like.upper() and like != like.lower():
        return real.upper()
    return real


def _half_names(names: dict[str, str]) -> dict[str, str]:
    """A first or last name written alone, when the stand-in and the real value
    are both two-word names: a model told about "Sylvie Nakashima" often writes
    "Sylvie". A half that is the same in both names, that appears in any real
    name, or that two stand-ins share with different real halves is left out."""
    real_words = {w for real in names.values() for w in real.lower().split()}
    halves: dict[str, str | None] = {}
    for stand_in, real in names.items():
        fake, actual = stand_in.split(), real.split()
        if len(fake) != 2 or len(actual) != 2:
            continue
        if not all(WORD.match(part) for part in fake + actual):
            continue
        for i, half in enumerate(fake):
            if half == actual[i] or half.lower() in real_words:
                continue
            seen = halves.get(half, ...)
            halves[half] = actual[i] if seen is ... or seen == actual[i] else None
    return {half: real for half, real in halves.items() if real is not None}


def restore(text: str, mapping: dict[str, str]) -> str:
    clean = {k: v for k, v in mapping.items() if isinstance(v, str) and k and k != v}
    whole = dict(clean)
    for stand_in, real in list(clean.items()):
        for form in (stand_in.lower(), stand_in.upper()):
            whole.setdefault(form, _same_case(form, real))
    halves = {half: real for half, real in _half_names(clean).items() if half not in whole}

    alternatives = [(key, re.escape(key)) for key in whole] + [
        (key, rf"(?<![^\W_]){re.escape(key)}(?![^\W_])") for key in halves
    ]
    if not alternatives:
        return text
    # Longest first, so a full name wins over the half it starts with.
    alternatives.sort(key=lambda a: len(a[0]), reverse=True)
    pattern = re.compile("|".join(source for _, source in alternatives))
    return pattern.sub(lambda m: whole.get(m.group(0), halves.get(m.group(0), m.group(0))), text)
