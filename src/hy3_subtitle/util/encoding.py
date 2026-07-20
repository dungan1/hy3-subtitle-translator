from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from charset_normalizer import from_bytes

from ..errors import InputFileError
from .hashing import sha256_bytes


@dataclass(frozen=True)
class DecodedFile:
    text: str
    encoding: str
    newline: str
    sha256: str


def read_text_file(path: Path) -> DecodedFile:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise InputFileError(f"无法读取输入文件：{exc}") from exc
    if not raw:
        raise InputFileError("输入文件为空")

    encoding: str
    if raw.startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"
    elif raw.startswith(b"\xff\xfe"):
        encoding = "utf-16-le"
    elif raw.startswith(b"\xfe\xff"):
        encoding = "utf-16-be"
    else:
        try:
            text = raw.decode("utf-8", errors="strict")
            encoding = "utf-8"
        except UnicodeDecodeError:
            match = from_bytes(raw).best()
            if match is None or match.encoding is None:
                raise InputFileError("无法可靠识别输入文件编码")
            encoding = match.encoding
            text = str(match)
    if "text" not in locals():
        try:
            text = raw.decode(encoding, errors="strict")
        except UnicodeError as exc:
            raise InputFileError(f"输入文件编码错误：{encoding}") from exc
    newline = "\r\n" if text.count("\r\n") > text.count("\n") / 2 else "\n"
    return DecodedFile(text=text, encoding=encoding, newline=newline, sha256=sha256_bytes(raw))

