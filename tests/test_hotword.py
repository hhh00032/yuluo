from __future__ import annotations

from yuluo.hotword.hot_rule import RuleCorrector


def test_regex_rules_are_applied_in_order():
    corrector = RuleCorrector()
    corrector.update_rules("赫兹 = Hz\n毫安时 = mAh\n零安时 = 零安时")
    assert corrector.substitute("电池容量四千毫安时，频率五十赫兹") == "电池容量四千mAh，频率五十Hz"


def test_comment_lines_are_ignored():
    corrector = RuleCorrector()
    corrector.update_rules("# 赫兹 = Hz\n\n毫安 = mA")
    assert corrector.substitute("五千毫安，五十赫兹") == "五千mA，五十赫兹"


def test_empty_rules_clear_previous_rules():
    corrector = RuleCorrector()
    corrector.update_rules("毫安 = mA")
    assert corrector.substitute("五千毫安") == "五千mA"
    corrector.update_rules("")
    assert corrector.substitute("五千毫安") == "五千毫安"


def test_phoneme_corrector_loads_and_learns_hotwords():
    from yuluo.hotword.hot_phoneme import PhonemeCorrector

    corrector = PhonemeCorrector(threshold=0.8, similar_threshold=0.6)
    assert corrector.update_hotwords("# 注释\n语落\nCapsWriter") >= 1
    result = corrector.correct("我们打开雨落软件。")
    assert "语落" in result.text
