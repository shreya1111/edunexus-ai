"""Round-robin passage selection with stable citations and bounded JSON overhead."""

from collections import deque

from sqlalchemy import select

from auth import require
from db import Chunk, Material
from provider import sensitive


def spread(items):
    if not items:
        return
    yield items[0]
    if len(items) > 1:
        yield items[-1]
    ranges = deque([(1, len(items) - 1)])
    while ranges:
        left, right = ranges.popleft()
        if left >= right:
            continue
        mid = (left + right) // 2
        yield items[mid]
        ranges.extend([(left, mid), (mid + 1, right)])


def select_context(s, course, ids):
    require(len(set(ids)) == len(ids), "Select each material once.", 422)
    materials = s.scalars(
        select(Material)
        .where(Material.course == course, Material.id.in_(ids))
        .order_by(Material.id)
    ).all()
    require(len(materials) == len(ids))
    groups = {m.id: [] for m in materials}
    for chunk in s.execute(
        select(Chunk.material, Chunk.id, Chunk.text)
        .where(Chunk.material.in_(ids))
        .order_by(Chunk.position)
    ):
        groups[chunk.material].append(chunk)
    budget = 48000
    sources = {}
    coverage = []
    queues = deque()
    for m in materials:
        all_chunks = groups[m.id]
        eligible = [x for x in all_chunks if not sensitive(x.text)]
        row = {
            "name": m.name,
            "total": len(all_chunks),
            "selected": 0,
            "excluded": len(all_chunks) - len(eligible),
        }
        coverage.append(row)
        queues.append((row, spread(eligible)))
    # Each of 12 full-size documents gets at least two chunks. Reserve room
    # for all three regions by clipping only when three full chunks won't fit.
    while queues and budget and len(sources) < 240:
        row, items = queues.popleft()
        for chunk in items:
            size = min(1600, 48000 // (3 * len(ids))) if row["selected"] < 3 else 1600
            text = chunk.text
            if len(text) > size:
                text = text[-size:] if row["selected"] == 1 else text[:size]
            if len(text) > budget:
                continue
            sources[chunk.id] = text
            budget -= len(text)
            row["selected"] += 1
            if len(text) < len(chunk.text):
                row["partial"] = row.get("partial", 0) + 1
            queues.append((row, items))
            break
    return sources, coverage
