from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from validator import (  # noqa: E402
    UTF8_BOM,
    validate_entry_tags,
    validate_hjson_pair,
    validate_localization_dir,
)


VALID_EN_HJSON = """\
Mods: {
\tSampleMod: {
\t\tItems: {
\t\t\tFireSword: {
\t\t\t\tDisplayName: "[c/FF4500:Blazing] Greatsword"
\t\t\t\tTooltip:
\t\t\t\t\t'''
\t\t\t\t\t{$CommonItemTooltip.PercentIncreasedMeleeDamage}
\t\t\t\t\tDeals {0} to {1} bonus [c/FF0000:Fire] damage [i:2] [i/s10:24]
\t\t\t\t\t'''
\t\t\t}
\t\t\tPlainRock: {
\t\t\t\tDisplayName: Plain Rock
\t\t\t\tTooltip: ""
\t\t\t}
\t\t\tInlineLine.Tooltip: "Line one\\nLine two [g:1]"
\t\t}
\t}
}
"""

VALID_ZH_HJSON = """\
Mods: {
\tSampleMod: {
\t\tItems: {
\t\t\tFireSword: {
\t\t\t\tDisplayName: "[c/FF4500:炽焰]巨剑"
\t\t\t\tTooltip:
\t\t\t\t\t'''
\t\t\t\t\t{$CommonItemTooltip.PercentIncreasedMeleeDamage}
\t\t\t\t\t造成 {0} 至 {1} 点额外[c/FF0000:火焰]伤害 [i:2] [i/s10:24]
\t\t\t\t\t'''
\t\t\t}
\t\t\tPlainRock: {
\t\t\t\tDisplayName: 普通石块
\t\t\t\tTooltip: ""
\t\t\t}
\t\t\tInlineLine.Tooltip: "第一行\\n第二行 [g:1]"
\t\t}
\t}
}
"""


def test_valid_hjson_pair_passes(tmp_path: Path) -> None:
    en_file = tmp_path / "en-US.hjson"
    zh_file = tmp_path / "zh-Hans.hjson"
    en_file.write_text(VALID_EN_HJSON, encoding="utf-8")
    zh_file.write_text(VALID_ZH_HJSON, encoding="utf-8")

    res = validate_localization_dir(tmp_path)
    assert res.ok, f"Expected 0 errors, got: {res.errors}"
    assert res.files_checked == 1
    assert res.entries_checked == 5


def test_utf8_bom_rejected(tmp_path: Path) -> None:
    en_file = tmp_path / "en-US.hjson"
    zh_file = tmp_path / "zh-Hans.hjson"
    en_file.write_text(VALID_EN_HJSON, encoding="utf-8")
    zh_file.write_bytes(UTF8_BOM + VALID_ZH_HJSON.encode("utf-8"))

    res = validate_hjson_pair(en_file, zh_file)
    assert not res.ok
    assert any("BOM" in err for err in res.errors)


def test_syntax_error_rejected(tmp_path: Path) -> None:
    en_file = tmp_path / "en-US.hjson"
    zh_file = tmp_path / "zh-Hans.hjson"
    en_file.write_text("Mods: {\n  A: Hello\n}\n", encoding="utf-8")
    zh_file.write_text("Mods: {\n  A: 你好\n", encoding="utf-8")  # missing closing '}'

    res = validate_hjson_pair(en_file, zh_file)
    assert not res.ok
    assert any("语法解析失败" in err for err in res.errors)

    # Also reject malformed single-line quoteless string root
    zh_file.write_text("Mods: { A: 你好 \n", encoding="utf-8")
    res2 = validate_hjson_pair(en_file, zh_file)
    assert not res2.ok
    assert any("语法解析失败" in err for err in res2.errors)


def test_key_tree_missing_extra_and_mismatch(tmp_path: Path) -> None:
    en_file = tmp_path / "en-US.hjson"
    zh_file = tmp_path / "zh-Hans.hjson"
    en_file.write_text(
        "Mods: {\n  A: {\n    Name: Sword\n    Tip: Sharp\n  }\n  B: Shield\n}\n",
        encoding="utf-8",
    )
    zh_file.write_text(
        "Mods: {\n  A: {\n    Name: 剑\n    ExtraKey: 多余\n  }\n  B: {\n    Nested: 错位\n  }\n}\n",
        encoding="utf-8",
    )

    res = validate_hjson_pair(en_file, zh_file)
    assert not res.ok
    joined = "\n".join(res.errors)
    assert "缺失 Key（漏翻）: 'Mods.A.Tip'" in joined
    assert "多余 Key（原文不存在）: 'Mods.A.ExtraKey'" in joined
    assert "层级结构错位 'Mods.B'" in joined


def test_dynamic_placeholders() -> None:
    # Reordered {1} and {0} is valid in natural Chinese grammar
    assert (
        validate_entry_tags(
            "K", "Deals {0} damage over {1}s", "在 {1} 秒内造成 {0} 点伤害"
        )
        == []
    )
    # Missing {1} fails
    errs = validate_entry_tags("K", "Deals {0} to {1} damage", "造成 {0} 点伤害")
    assert any("动态参数占位符不一致" in e for e in errs)


def test_localization_references() -> None:
    en = "{$CommonItemTooltip.PercentIncreasedDamage} and {$Mods.Foo.Common.Tip}"
    zh_ok = "{$CommonItemTooltip.PercentIncreasedDamage}以及{$Mods.Foo.Common.Tip}"
    assert validate_entry_tags("K", en, zh_ok) == []

    zh_bad = "{$CommonItemTooltip.PercentIncreasedDamage}以及{$Mods.Foo.Common.Wrong}"
    errs = validate_entry_tags("K", en, zh_bad)
    assert any("本地化键引用不一致" in e for e in errs)

    zh_unclosed = "{$CommonItemTooltip.PercentIncreasedDamage"
    errs2 = validate_entry_tags("K", "{$CommonItemTooltip.PercentIncreasedDamage}", zh_unclosed)
    assert any("未闭合" in e or "本地化键引用不一致" in e for e in errs2)


@pytest.mark.parametrize(
    "en_tag,zh_tag,should_pass",
    [
        ("Cost: [i:2] [i/s10:73]", "花费：[i:2] [i/s10:73]", True),
        ("Press [g:1] to talk to [n:22]", "按 [g:1] 与 [n:22] 对话", True),
        ("Unlock [a:TIMBER]", "解锁 [a:TIMBER]", True),
        ("Cost: [i/s10:73]", "花费：[i/s5:73]", False),
        ("Press [g:1]", "按按键", False),
    ],
)
def test_item_icon_achievement_tags(en_tag: str, zh_tag: str, should_pass: bool) -> None:
    errs = validate_entry_tags("K", en_tag, zh_tag)
    assert (errs == []) is should_pass


@pytest.mark.parametrize(
    "en_text,zh_text,should_pass",
    [
        ("Inflicts [c/FF0000:Fire]!", "施加[c/FF0000:火焰]！", True),
        ("[c/00FFAA: Tier 1] & [c/FFAA00:Tier 2]", "[c/00FFAA:一阶]与[c/FFAA00:二阶]", True),
        ("Inflicts [c/FF0000:Fire]!", "施加[c/00FF00:火焰]！", False),  # wrong hex
        ("Inflicts [c/FF0000:Fire]!", "施加[c/FF0000:火焰！", False),  # missing closing ]
        ("Inflicts [c/FF0000:Fire]!", "施加[c/FF0000:火焰]]！", False),  # extra stray ]
        ("Inflicts [c/FF0000:Fire]!", "施加[c/FF0000:]！", False),  # empty color text
    ],
)
def test_color_tags(en_text: str, zh_text: str, should_pass: bool) -> None:
    errs = validate_entry_tags("K", en_text, zh_text)
    assert (errs == []) is should_pass


def test_multiline_and_newline_structure(tmp_path: Path) -> None:
    en_file = tmp_path / "en-US.hjson"
    zh_file = tmp_path / "zh-Hans.hjson"
    en_file.write_text(
        "Mods: {\n  Tip:\n    '''\n    Line 1\n    Line 2\n    '''\n}\n",
        encoding="utf-8",
    )
    # Converted '''...''' into single-line \n string -> should fail structural check
    zh_file.write_text(
        'Mods: {\n  Tip: "第一行\\n第二行"\n}\n',
        encoding="utf-8",
    )
    res = validate_hjson_pair(en_file, zh_file)
    assert not res.ok
    assert any("多行文本块" in e for e in res.errors)

    # Line count mismatch inside '''...''' -> should also fail
    zh_file.write_text(
        "Mods: {\n  Tip:\n    '''\n    只有一行\n    '''\n}\n",
        encoding="utf-8",
    )
    res2 = validate_hjson_pair(en_file, zh_file)
    assert not res2.ok
    assert any("换行符数量不一致" in e for e in res2.errors)


def test_missing_zh_file_detected(tmp_path: Path) -> None:
    (tmp_path / "en-US_Mods.Demo.hjson").write_text("Mods: { Demo: { A: Hi } }\n", encoding="utf-8")
    res = validate_localization_dir(tmp_path)
    assert not res.ok
    assert any("缺失对应的简体中文文件: 'zh-Hans_Mods.Demo.hjson'" in e for e in res.errors)
