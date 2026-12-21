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


class Demo:
    def generate(self, chunks, count, difficulty, avoid):
        items = []
        for quote, stem, choices, explanation in examples:
            cid = next((k for k, v in chunks.items() if quote in v), None)
            if cid and stem not in avoid:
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
