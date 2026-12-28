"""Hotword list parsing and optional punctuation trimming."""

from __future__ import annotations

import re

_TRAILING_PUNCT = re.compile(r"[，。、；：？！,.;:?!\s]+$")
_TRAILING_WITH_QUOTE = re.compile(r"([，。、；：？！,.;:?!])+([”’」』）】\"']?)\s*$")


def parse_hotwords(text: str) -> list[str]:
    seen: set[str] = set()
    words: list[str] = []
    for line in (text or "").splitlines():
        word = line.strip()
        if not word or word in seen:
            continue
        seen.add(word)
        words.append(word)
    return words


def parse_rules(text: str) -> list[str]:
    rules: list[str] = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        rules.append(stripped)
    return rules


def strip_trailing_punctuation(text: str) -> str:
    """收起句末的逗号、句号等，不动句中的标点。"""
    value = (text or "").strip()
    if not value:
        return value
    value = _TRAILING_PUNCT.sub("", value)
    # 处理 你好。” 这类标点在引号前的情况
    match = _TRAILING_WITH_QUOTE.search(value)
    if match:
        value = value[: match.start()] + match.group(2)
    return value.strip()
