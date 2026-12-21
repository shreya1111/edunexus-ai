"""Offline examples only. Never called on a failed live request."""

from provider import Batch, Choice, Draft

examples = [
    (
        "The Nyquist frequency equals half the sampling rate.",
        "What fraction of the sampling rate gives the Nyquist frequency?",
        ["half", "twice", "one third", "one quarter"],
        "The Nyquist limit divides the sampling rate by two.",
    ),
    (
        "A recorder sampling at 48 kHz therefore has a Nyquist frequency of 24 kHz.",
        "What is the Nyquist frequency of a recorder sampling at 48 kHz?",
        ["24 kHz", "96 kHz", "12 kHz", "6 kHz"],
        "Half of the recorder’s sampling rate is 24 kHz.",
    ),
    (
        "Aliasing makes a high frequency appear as a lower frequency in sampled data.",
        "Which effect makes a high frequency appear lower in sampled data?",
        ["Aliasing", "Clipping", "Quantization", "Amplification"],
        "Aliasing changes the apparent frequency.",
    ),
    (
        "An anti-aliasing filter removes high frequencies before sampling.",
        "When does an anti-aliasing filter remove high frequencies?",
        ["before sampling", "after sampling", "during playback", "during compression"],
        "Filtering before sampling prevents high frequencies from folding back.",
    ),
    (
        "The sampling rate counts measurements per second and is expressed in hertz.",
        "Which unit measures the sampling rate?",
        ["hertz", "volts", "metres", "bytes"],
        "Hertz measures the number of samples per second.",
    ),
    (
        "For a 6 kHz tone, choose a sampling rate above 12 kHz.",
        "What sampling rate does the lesson recommend for a 6 kHz tone?",
        ["above 12 kHz", "below 6 kHz", "exactly 6 kHz", "exactly 12 kHz"],
        "The sampling rate must exceed twice the tone frequency.",
    ),
]


def allowed_stems(stem):
    # Closed set of editorial transformations. Never infer equivalence by keyword overlap.
    stems = {stem, "In this lesson, " + stem, stem + " (sampling)"}
    if stem.startswith("What "):
        stems.add("Which " + stem[5:])
    if stem.startswith("What fraction of ") and " gives " in stem:
        subject, target = stem[17:].rstrip("?").split(" gives ", 1)
        stems.add(f"How large is {target} as a fraction of {subject}?")
    return stems


class Demo:
    def verify(self, item):
        return any(
            item.quote == quote
            and item.stem in allowed_stems(stem)
            and item.explanation == explanation
            and {o.id: o.text for o in item.options} == dict(zip("ABCD", choices))
            and item.correctOptionId == "A"
            for quote, stem, choices, explanation in examples
        )

    def generate(self, chunks, count, difficulty, avoid):
        items = []
        for quote, stem, choices, explanation in examples:
            cid = next((k for k, v in chunks.items() if quote in v), None)
            if cid and allowed_stems(stem).isdisjoint(avoid):
                items.append(
                    Draft(
                        stem=stem,
                        options=[Choice(id=k, text=v) for k, v in zip("ABCD", choices)],
                        correctOptionId="A",
                        explanation=explanation,
                        quote=quote,
                        chunkId=cid,
                        difficulty=difficulty,
                    )
                )
        return Batch(questions=items[:count])
