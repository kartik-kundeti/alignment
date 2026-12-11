"""Reads a remote zip file over HTTP range requests, so single members can be fetched without
downloading the whole archive. Used for the Public Jira dataset (5.8 GB on Zenodo).

Usage:
  python calibration/scripts/remote_zip.py list
  python calibration/scripts/remote_zip.py get <member-name> <out-path>
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://zenodo.org/api/records/15719919/files/2025-06-23%20ThePublicJiraDataset.zip/content"


class HttpFile(io.RawIOBase):
    def __init__(self, url):
        self.url = url
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req) as r:
            self.size = int(r.headers["Content-Length"])
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, b):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(b), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req) as r:
            data = r.read()
        b[:len(data)] = data
        self.pos += len(data)
        return len(data)


def open_remote():
    return zipfile.ZipFile(io.BufferedReader(HttpFile(URL), buffer_size=1 << 20))


if __name__ == "__main__":
    z = open_remote()
    if sys.argv[1] == "list":
        for info in z.infolist():
            print(f"{info.file_size:>14,}  {info.compress_size:>14,}  {info.filename}")
    elif sys.argv[1] == "get":
        out = Path(sys.argv[3])
        out.parent.mkdir(parents=True, exist_ok=True)
        with z.open(sys.argv[2]) as src, out.open("wb") as dst:
            while chunk := src.read(1 << 20):
                dst.write(chunk)
        print("saved", out, out.stat().st_size)
