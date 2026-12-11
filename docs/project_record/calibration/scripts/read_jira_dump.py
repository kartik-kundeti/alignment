"""Reads Jira issues from the Public Jira dataset zip without restoring it into MongoDB.

The dataset is one mongodump archive (gzip) stored inside a zip. Both layers are stream
compressed, so the dump is decompressed and parsed in one pass. Only Task and Sub-task
issues are kept, from every instance, so the later random draw covers the whole dataset
(DECISIONS.md F1 row 16).

Layers: zip (deflate) -> gzip -> mongodump archive -> BSON documents.
Archive format: magic, prelude document, then blocks. Each block is a header document
{db, collection, EOF, CRC} followed by BSON documents and a -1 terminator.

Usage: python calibration/scripts/read_jira_partial.py explore
       python calibration/scripts/read_jira_partial.py extract
"""
import json
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

import bson

ROOT = Path(__file__).resolve().parents[2]
PARTIAL = ROOT / "data" / "raw" / "jira" / "ThePublicJiraDataset.zip"  # full file, md5 checked
HEADER_OFFSET = 473651  # local header offset of the dump member, read from the zip directory
MAGIC = 0x8199E26D


def stream():
    """Yields decompressed archive bytes from the partial zip."""
    with PARTIAL.open("rb") as f:
        f.seek(HEADER_OFFSET)
        hdr = f.read(30)
        assert hdr[:4] == b"PK\x03\x04"
        name_len, extra_len = struct.unpack("<HH", hdr[26:30])
        f.seek(HEADER_OFFSET + 30 + name_len + extra_len)
        inflate = zlib.decompressobj(-15)
        gunzip = zlib.decompressobj(16 + zlib.MAX_WBITS)
        while chunk := f.read(1 << 20):
            try:
                yield gunzip.decompress(inflate.decompress(chunk))
            except zlib.error:
                return


class Reader:
    def __init__(self):
        self.gen = stream()
        self.buf = bytearray()

    def need(self, n):
        while len(self.buf) < n:
            nxt = next(self.gen, None)
            if nxt is None:
                raise EOFError
            self.buf += nxt

    def take(self, n):
        self.need(n)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def peek_int(self):
        self.need(4)
        return struct.unpack("<i", self.buf[:4])[0]

    def doc(self):
        size = self.peek_int()
        return bson.decode(self.take(size))


def documents():
    """Yields (collection, document) pairs until the partial data runs out."""
    r = Reader()
    try:
        assert struct.unpack("<I", r.take(4))[0] == MAGIC
        r.doc()  # prelude
        while True:
            header = r.doc()
            coll = header.get("collection")
            while r.peek_int() != -1:
                yield coll, r.doc()
            r.take(4)
    except EOFError:
        return


def explore():
    counts, examples = Counter(), {}
    for coll, d in documents():
        counts[coll] += 1
        examples.setdefault(coll, d)
    for coll, n in counts.most_common():
        print(coll, n)
    for coll, d in examples.items():
        print("\n==", coll, "keys:", list(d.keys())[:15])
        fields = d.get("fields") or {}
        print("   fields keys:", list(fields.keys())[:40])


def text_of(value):
    return value if isinstance(value, str) else ""


def extract(out=ROOT / "data" / "interim" / "jira_tasks_full.jsonl"):
    out.parent.mkdir(parents=True, exist_ok=True)
    n, seen = 0, Counter()
    with out.open("w", encoding="utf-8") as f:
        for coll, d in documents():
            seen[coll] += 1
            fields = d.get("fields") or {}
            if (fields.get("issuetype") or {}).get("name") not in ("Task", "Sub-task"):
                continue
            desc = text_of(fields.get("description"))
            if not desc:
                continue
            f.write(json.dumps({
                "repo": coll, "key": d.get("key"), "issuetype": (fields.get("issuetype") or {}).get("name"),
                "summary": text_of(fields.get("summary")), "description": desc,
                "comments": [text_of(c.get("body")) for c in ((fields.get("comment") or {}).get("comments") or [])],
            }, ensure_ascii=False, default=str) + "\n")
            n += 1
    print("documents read per collection:", dict(seen))
    print("Task and Sub-task issues with a description:", n)


if __name__ == "__main__":
    {"explore": explore, "extract": extract}[sys.argv[1]]()
