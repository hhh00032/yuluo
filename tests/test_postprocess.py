from __future__ import annotations

import pytest

from yuluo.postprocess import parse_hotwords, parse_rules, strip_trailing_punctuation


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("你好，世界。", "你好，世界"),
        ("第一句，第二句；", "第一句，第二句"),
        ("  保留句中标点，只收句尾？！  ", "保留句中标点，只收句尾"),
        ("他说“你好。”", "他说“你好”"),
        ("no trailing punct!", "no trailing punct"),
        ("", ""),
        ("   ", ""),
        ("真的吗？！", "真的吗"),
    ],
)
def test_strip_trailing_punctuation(raw, expected):
    assert strip_trailing_punctuation(raw) == expected


def test_parse_hotwords_trims_and_deduplicates():
    assert parse_hotwords(" 语落 \n\nCapsWriter\n语落\r\n 雨落 ") == ["语落", "CapsWriter", "雨落"]
    assert parse_hotwords("") == []


def test_parse_rules_skips_blank_and_comment_lines():
    raw = "# 注释\n\n 零安时 = mAh \n# 另一条注释\n赫兹 = Hz\n"
    assert parse_rules(raw) == ["零安时 = mAh", "赫兹 = Hz"]
    assert parse_rules(None) == []
