from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import hjson

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_MODS_DIR = PROJECT_ROOT / "workspace" / "raw_mods"

UTF8_BOM = b"\xef\xbb\xbf"

# Terraria 1.4.4 localization tag & placeholder patterns
DYNAMIC_ARG_RE = re.compile(r"\{\d+\}")
LOC_REF_RE = re.compile(r"\{\$[^}]+\}")
UNCLOSED_LOC_REF_RE = re.compile(r"\{\$(?![^}]*\})")
ITEM_ICON_TAG_RE = re.compile(r"\[(?:i|g|n|a)(?:/[^\]:]+)?:[^\]]+\]")
COLOR_PREFIX_RE = re.compile(r"\[c/[0-9a-fA-F]{6}:")
CLOSED_COLOR_TAG_RE = re.compile(r"\[c/[0-9a-fA-F]{6}:([^\]]*)\]")


@dataclass
class ValidationResult:
    files_checked: int = 0
    entries_checked: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def merge(self, other: ValidationResult) -> None:
        self.files_checked += other.files_checked
        self.entries_checked += other.entries_checked
        self.errors.extend(other.errors)


def load_hjson_strict(
    path: Path, *, require_no_bom: bool = True
) -> tuple[dict[str, Any] | None, str | None, list[str]]:
    """Read and parse an HJSON file, verifying UTF-8 (no BOM) and dict root."""
    errors: list[str] = []
    if not path.is_file():
        return None, None, [f"[{path.name}] 文件不存在: {path}"]

    raw_bytes = path.read_bytes()
    if require_no_bom and raw_bytes.startswith(UTF8_BOM):
        errors.append(f"[{path.name}] 编码违规：检测到 UTF-8 BOM 头（必须为 UTF-8 无 BOM）")

    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, None, errors + [f"[{path.name}] UTF-8 解码失败: {exc}"]

    if require_no_bom and raw_text.startswith("\ufeff"):
        errors.append(f"[{path.name}] 编码违规：文本起始处含有 BOM 字符 U+FEFF")

    # Strip BOM character only for syntax check continuation if present
    parse_input = raw_text.lstrip("\ufeff")
    try:
        parsed = hjson.loads(parse_input)
    except Exception as exc:
        return None, raw_text, errors + [f"[{path.name}] HJSON 语法解析失败: {exc}"]

    if not isinstance(parsed, dict):
        return (
            None,
            raw_text,
            errors
            + [
                f"[{path.name}] HJSON 语法解析失败：根节点必须为对象字典，实际为 {type(parsed).__name__}"
            ],
        )

    return dict(parsed), raw_text, errors


def validate_entry_tags(
    key_path: str, en_val: str, zh_val: str, file_label: str = ""
) -> list[str]:
    """Validate Terraria placeholders, tags, color brackets, and line breaks for one leaf entry."""
    prefix = f"[{file_label}] " if file_label else ""
    loc = f"{prefix}Key '{key_path}'"
    errors: list[str] = []

    # 0. Empty vs non-empty consistency
    if en_val == "" and zh_val != "":
        errors.append(f"{loc}: 原文为空字符串 \"\"，译文必须保持为空字符串（当前为 {zh_val!r}）")
        return errors
    if en_val.strip() != "" and zh_val.strip() == "":
        errors.append(f"{loc}: 译文为空（疑似漏翻），原文为 {en_val!r}")
        return errors

    # 1. Dynamic parameters {0}, {1}, ...
    en_args = Counter(DYNAMIC_ARG_RE.findall(en_val))
    zh_args = Counter(DYNAMIC_ARG_RE.findall(zh_val))
    if en_args != zh_args:
        errors.append(
            f"{loc}: 动态参数占位符不一致 -> 原文 {dict(en_args)} vs 译文 {dict(zh_args)}"
        )

    # 2. Localization key references {$...}
    if UNCLOSED_LOC_REF_RE.search(zh_val):
        errors.append(f"{loc}: 译文存在未闭合的本地化引用 '{{$'")
    en_refs = Counter(LOC_REF_RE.findall(en_val))
    zh_refs = Counter(LOC_REF_RE.findall(zh_val))
    if en_refs != zh_refs:
        errors.append(
            f"{loc}: 本地化键引用不一致 -> 原文 {dict(en_refs)} vs 译文 {dict(zh_refs)}"
        )

    # 3. Item / Glyph / NPC / Achievement tags [i:...], [i/s10:2], [g:...], [n:...], [a:...]
    en_icons = Counter(ITEM_ICON_TAG_RE.findall(en_val))
    zh_icons = Counter(ITEM_ICON_TAG_RE.findall(zh_val))
    if en_icons != zh_icons:
        errors.append(
            f"{loc}: 物品/图标/成就标签不一致 -> 原文 {dict(en_icons)} vs 译文 {dict(zh_icons)}"
        )

    # 4. Color tags [c/RRGGBB:Text]
    en_color_prefixes = COLOR_PREFIX_RE.findall(en_val)
    zh_color_prefixes = COLOR_PREFIX_RE.findall(zh_val)
    if Counter(en_color_prefixes) != Counter(zh_color_prefixes):
        errors.append(
            f"{loc}: 颜色标签前缀不一致 -> 原文 {en_color_prefixes} vs 译文 {zh_color_prefixes}"
        )

    zh_closed_colors = CLOSED_COLOR_TAG_RE.findall(zh_val)
    if len(zh_closed_colors) != len(zh_color_prefixes):
        errors.append(
            f"{loc}: 颜色标签未正确闭合 ']'（前缀数量={len(zh_color_prefixes)}，完整闭合数量={len(zh_closed_colors)}）"
        )
    else:
        en_closed_colors = CLOSED_COLOR_TAG_RE.findall(en_val)
        en_empty_colors = sum(1 for body in en_closed_colors if body == "")
        zh_empty_colors = sum(1 for body in zh_closed_colors if body == "")
        if zh_empty_colors > en_empty_colors:
            errors.append(f"{loc}: 颜色标签内部文本为空（例如 [c/RRGGBB:]）")

    # Bracket balance parity check (catches stray extra ']' or unclosed '[')
    en_bracket_delta = en_val.count("[") - en_val.count("]")
    zh_bracket_delta = zh_val.count("[") - zh_val.count("]")
    if en_bracket_delta != zh_bracket_delta:
        errors.append(
            f"{loc}: 方括号 '[' 与 ']' 闭合平衡不一致 -> "
            f"原文('['={en_val.count('[')}, ']'={en_val.count(']')}) vs "
            f"译文('['={zh_val.count('[')}, ']'={zh_val.count(']')})"
        )

    # 5. Line break count parity (\n inside single-line escapes or '''...''' blocks)
    en_newlines = en_val.replace("\r\n", "\n").count("\n")
    zh_newlines = zh_val.replace("\r\n", "\n").count("\n")
    if en_newlines != zh_newlines:
        errors.append(
            f"{loc}: 换行符数量不一致 -> 原文 {en_newlines} 个换行 vs 译文 {zh_newlines} 个换行"
        )

    return errors


def compare_trees(
    en_node: Any,
    zh_node: Any,
    *,
    prefix: str = "",
    file_label: str = "",
) -> tuple[int, list[str]]:
    """Recursively compare key trees and validate all leaf string pairs."""
    errors: list[str] = []
    entries = 0
    tag_prefix = f"[{file_label}] " if file_label else ""
    display_path = prefix or "<root>"

    if isinstance(en_node, dict) != isinstance(zh_node, dict):
        en_type = "dict" if isinstance(en_node, dict) else type(en_node).__name__
        zh_type = "dict" if isinstance(zh_node, dict) else type(zh_node).__name__
        errors.append(
            f"{tag_prefix}层级结构错位 '{display_path}': 原文类型为 {en_type}，译文类型为 {zh_type}"
        )
        return entries, errors

    if isinstance(en_node, dict):
        en_keys = set(en_node.keys())
        zh_keys = set(zh_node.keys())

        missing = sorted(en_keys - zh_keys)
        extra = sorted(zh_keys - en_keys)
        for k in missing:
            full_k = f"{prefix}.{k}" if prefix else str(k)
            errors.append(f"{tag_prefix}缺失 Key（漏翻）: '{full_k}'")
        for k in extra:
            full_k = f"{prefix}.{k}" if prefix else str(k)
            errors.append(f"{tag_prefix}多余 Key（原文不存在）: '{full_k}'")

        for k in en_node.keys():
            if k not in zh_node:
                continue
            full_k = f"{prefix}.{k}" if prefix else str(k)
            sub_count, sub_errors = compare_trees(
                en_node[k], zh_node[k], prefix=full_k, file_label=file_label
            )
            entries += sub_count
            errors.extend(sub_errors)
        return entries, errors

    if not isinstance(en_node, str) or not isinstance(zh_node, str):
        errors.append(
            f"{tag_prefix}叶子节点类型错误 '{display_path}': "
            f"原文={type(en_node).__name__}, 译文={type(zh_node).__name__}"
        )
        return entries, errors

    entries += 1
    errors.extend(validate_entry_tags(display_path, en_node, zh_node, file_label=file_label))
    return entries, errors


def validate_raw_multiline_structure(
    en_raw: str, zh_raw: str, file_label: str
) -> list[str]:
    """Ensure HJSON '''...''' multiline block delimiters and escaped \\n usage remain structurally consistent."""
    errors: list[str] = []
    en_triple = en_raw.count("'''")
    zh_triple = zh_raw.count("'''")
    if zh_triple % 2 != 0:
        errors.append(f"[{file_label}] 多行文本块 ''' 数量为奇数 ({zh_triple})，存在未闭合块")
    elif en_triple != zh_triple:
        errors.append(
            f"[{file_label}] HJSON 多行文本块 '''...''' 结构数量不一致 -> "
            f"原文 {en_triple // 2} 个块 vs 译文 {zh_triple // 2} 个块"
        )
    return errors


def validate_hjson_pair(en_path: Path, zh_path: Path) -> ValidationResult:
    result = ValidationResult(files_checked=1)
    en_tree, en_raw, en_errs = load_hjson_strict(en_path, require_no_bom=False)
    zh_tree, zh_raw, zh_errs = load_hjson_strict(zh_path, require_no_bom=True)
    result.errors.extend(en_errs)
    result.errors.extend(zh_errs)

    if en_tree is None or zh_tree is None or en_raw is None or zh_raw is None:
        return result

    result.errors.extend(validate_raw_multiline_structure(en_raw, zh_raw, zh_path.name))
    checked, tree_errs = compare_trees(en_tree, zh_tree, file_label=zh_path.name)
    result.entries_checked += checked
    result.errors.extend(tree_errs)
    return result


def validate_localization_dir(loc_dir: Path) -> ValidationResult:
    result = ValidationResult()
    if not loc_dir.is_dir():
        result.errors.append(f"Localization 目录不存在: {loc_dir}")
        return result

    en_files = sorted(loc_dir.glob("en-US*.hjson"))
    zh_files = sorted(loc_dir.glob("zh-Hans*.hjson"))

    if not en_files:
        result.errors.append(f"未在 {loc_dir} 下找到任何 en-US*.hjson 原文文件")
        return result

    expected_zh_names = {
        "zh-Hans" + en_f.name[len("en-US") :]: en_f for en_f in en_files
    }
    actual_zh_names = {zh_f.name: zh_f for zh_f in zh_files}

    for exp_name, en_f in sorted(expected_zh_names.items()):
        if exp_name not in actual_zh_names:
            result.errors.append(
                f"缺失对应的简体中文文件: '{exp_name}'（对应原文 '{en_f.name}'）"
            )
            continue
        pair_res = validate_hjson_pair(en_f, actual_zh_names[exp_name])
        result.merge(pair_res)

    for act_name in sorted(set(actual_zh_names.keys()) - set(expected_zh_names.keys())):
        result.errors.append(f"存在无对应 en-US 原文的孤立译文文件: '{act_name}'")

    return result


def find_default_loc_dirs() -> list[Path]:
    if not RAW_MODS_DIR.is_dir():
        return []
    return sorted(
        p / "Localization"
        for p in RAW_MODS_DIR.iterdir()
        if p.is_dir() and (p / "Localization").is_dir()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="tModLoader 1.4.4 HJSON 简体中文本地化严格校验器"
    )
    parser.add_argument(
        "loc_dir",
        nargs="?",
        help="要校验的 Localization 目录路径（默认自动扫描 workspace/raw_mods/*/Localization）",
    )
    args = parser.parse_args(argv)

    if args.loc_dir:
        loc_dirs = [Path(args.loc_dir)]
    else:
        loc_dirs = find_default_loc_dirs()

    if not loc_dirs:
        print("[ERROR] 未找到待校验的 Localization 目录。", file=sys.stderr)
        return 1

    overall = ValidationResult()
    for loc_dir in loc_dirs:
        print(f"=== 正在校验目录: {loc_dir} ===")
        res = validate_localization_dir(loc_dir)
        overall.merge(res)

    print(
        f"\n校验统计: 共校验 {overall.files_checked} 对 HJSON 文件, "
        f"{overall.entries_checked} 条叶子词条, 发现 {len(overall.errors)} 个错误。"
    )
    if not overall.ok:
        print("\n[FAIL] 校验未通过，错误详情如下：")
        for idx, err in enumerate(overall.errors, start=1):
            print(f"  {idx}. {err}")
        return 1

    print("[PASS] 100% 零报错通过所有语法、Key 树结构与泰拉瑞亚标签校验！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
