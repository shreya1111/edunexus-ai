"""Read Word 97–2003 main-story text in the bounded ingestion subprocess.

MS-DOC §2.4.1 and §3.1 describe the character positions and piece table.
No office executable, embedded object, external link or macro is invoked.
"""

from struct import unpack_from


def main_text(doc, table):
    magic, version = unpack_from("<HH", doc)
    if magic != 0xA5EC or version < 0xC1:
        raise ValueError()
    (characters,) = unpack_from("<I", doc, 0x4C)  # FibRgLw97.ccpText
    start, length = unpack_from("<II", doc, 0x1A2)  # fcClx, lcbClx
    if not 0 < characters <= 360000 or start + length > len(table):
        raise ValueError()
    clx = memoryview(table)[start : start + length]
    pos = 0
    while pos < length and clx[pos] == 1:  # Skip formatting runs.
        pos += 3 + unpack_from("<H", clx, pos + 1)[0]
    if pos >= length or clx[pos] != 2:
        raise ValueError()
    (size,) = unpack_from("<I", clx, pos + 1)
    pieces = clx[pos + 5 :]
    count, remainder = divmod(size - 4, 12)
    if size != len(pieces) or remainder or not 1 <= count <= 65536:
        raise ValueError()
    # PlcPcd has count + 1 character positions followed by count descriptors.
    if unpack_from("<I", pieces)[0] != 0:
        raise ValueError()
    text = []
    for i in range(count):
        left, right = unpack_from("<II", pieces, 4 * i)
        if left >= right:
            raise ValueError()
        (fc,) = unpack_from("<I", pieces, 4 * (count + 1) + 8 * i + 2)
        compressed = bool(fc & 0x40000000)
        offset = fc & 0x3FFFFFFF
        if compressed:
            offset //= 2
        end = offset + (min(right, characters) - left) * (1 if compressed else 2)
        if offset < 0x1AA or end > len(doc):
            raise ValueError()
        text.append(doc[offset:end].decode("cp1252" if compressed else "utf-16-le"))
        if right >= characters:
            return "".join(text)
    raise ValueError()


def paragraphs(ole, flags):
    doc = ole.openstream("WordDocument").read()
    table = ole.openstream("1Table" if flags & 0x200 else "0Table").read()
    body = main_text(doc, table)
    # Exclude field instructions, retaining only displayed results.
    visible = []
    fields = []
    for char in body:
        if char == "\x13":
            if len(fields) >= 32:
                raise ValueError()
            fields.append(False)
        elif char == "\x14" and fields:
            fields[-1] = True
        elif char == "\x15" and fields:
            fields.pop()
        elif all(fields):
            visible.append(char if char >= " " or char == "\r" else " ")
    if fields:
        raise ValueError()
    for i, paragraph in enumerate("".join(visible).rstrip("\r").split("\r"), 1):
        if i > 3000:
            raise ValueError()
        yield f"Paragraph {i}", paragraph
