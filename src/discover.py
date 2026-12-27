from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

import hjson
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CANDIDATES_DIR = PROJECT_ROOT / "workspace" / "candidates"
RAW_MODS_DIR = PROJECT_ROOT / "workspace" / "raw_mods"

GITHUB_API = "https://api.github.com"
RAW_GITHUB = "https://raw.githubusercontent.com"

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "Terraria-tModLoader-1.4.4-L10n-Agent/1.0",
}

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
CHAT_TAG_RE = re.compile(r"\[c/[0-9a-fA-F]{6}:([^\]]+)\]")


@dataclass
class ModCandidate:
    full_name: str
    html_url: str
    default_branch: str
    stars: int
    pushed_at: str
    repo_description: str
    internal_name: str
    display_name: str
    author: str
    version: str
    has_description_txt: bool
    en_files: list[str] = field(default_factory=list)
    total_leaves: int = 0
    non_empty_leaves: int = 0
    tagged_leaves: int = 0
    score: float = 0.0


def request_with_backoff(
    session: requests.Session,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    is_api: bool = True,
    max_retries: int = 4,
) -> requests.Response | None:
    """Perform HTTP GET with automatic rate-limit handling (no token required)."""
    for attempt in range(max_retries):
        try:
            resp = session.get(url, params=params, timeout=20)
        except requests.RequestException as exc:
            wait = 3 * (attempt + 1)
            print(f"  [WARN] Network error on {url}: {exc}. Retrying in {wait}s...")
            time.sleep(wait)
            continue

        if resp.status_code == 404:
            return None

        if resp.status_code in (403, 429):
            reset_ts = resp.headers.get("X-RateLimit-Reset")
            retry_after = resp.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                wait = int(retry_after) + 2
            elif reset_ts and reset_ts.isdigit():
                wait = max(5, int(reset_ts) - int(time.time()) + 2)
            else:
                wait = 15 * (attempt + 1)
            wait = min(wait, 75)
            print(f"  [RATE-LIMIT] HTTP {resp.status_code} on {url}. Sleeping {wait}s...")
            time.sleep(wait)
            continue

        if resp.status_code >= 500:
            wait = 4 * (attempt + 1)
            print(f"  [WARN] GitHub server {resp.status_code}. Retrying in {wait}s...")
            time.sleep(wait)
            continue

        if is_api:
            remaining = resp.headers.get("X-RateLimit-Remaining")
            if remaining is not None and remaining.isdigit() and int(remaining) <= 1:
                print("  [RATE-LIMIT] Low remaining quota; pacing requests (6s)...")
                time.sleep(6)

        resp.raise_for_status()
        return resp
    return None


def fetch_raw_text(
    session: requests.Session, full_name: str, branch: str, rel_path: str
) -> str | None:
    encoded_path = "/".join(quote(part) for part in rel_path.split("/"))
    url = f"{RAW_GITHUB}/{full_name}/{quote(branch)}/{encoded_path}"
    resp = request_with_backoff(session, url, is_api=False)
    if resp is None:
        return None
    # Decode UTF-8 (strip BOM if source author saved with BOM)
    return resp.content.decode("utf-8-sig", errors="replace")


def parse_build_txt(text: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("//") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        meta[k.strip()] = v.strip()
    return meta


def merge_dicts(target: dict[str, Any], source: dict[str, Any]) -> None:
    for k, v in source.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            merge_dicts(target[k], v)
        else:
            target[k] = v


def collect_leaf_strings(node: Any, prefix: str = "") -> list[tuple[str, str]]:
    """Return list of (dotted_key, string_value) for all leaf entries."""
    leaves: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for k, v in node.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            leaves.extend(collect_leaf_strings(v, key_path))
    else:
        leaves.append((prefix, str(node)))
    return leaves


def has_non_string_leaf(node: Any) -> bool:
    if isinstance(node, dict):
        if not node:
            return False
        return any(has_non_string_leaf(v) for v in node.values())
    return not isinstance(node, str)


def extract_internal_name(
    csproj_files: list[str], en_files: list[str], merged_tree: dict[str, Any], repo_name: str
) -> str | None:
    # 1. Check Mods.<InternalName> in HJSON tree
    mods_node = merged_tree.get("Mods")
    hjson_mod_names: list[str] = []
    if isinstance(mods_node, dict):
        hjson_mod_names = [str(k) for k in mods_node.keys()]

    # 2. Check en-US_Mods.<InternalName>*.hjson filename convention
    file_mod_names: list[str] = []
    for path in en_files:
        fname = path.split("/")[-1]
        m = re.match(r"^en-US_Mods\.([A-Za-z0-9_]+?)(?:\..+)?\.hjson$", fname)
        if m:
            file_mod_names.append(m.group(1))

    csproj_stems = [Path(p).stem for p in csproj_files]

    if len(csproj_stems) == 1:
        stem = csproj_stems[0]
        if hjson_mod_names and stem not in hjson_mod_names:
            return None
        return stem

    if len(hjson_mod_names) == 1:
         candidate = hjson_mod_names[0]
         if not csproj_stems or candidate in csproj_stems:
             return candidate

    if len(file_mod_names) >= 1 and len(set(file_mod_names)) == 1:
        return file_mod_names[0]

    sanitized = re.sub(r"[^A-Za-z0-9_]", "", repo_name)
    return sanitized or None


def list_repo_blobs(
    session: requests.Session, full_name: str, branch: str
) -> list[str] | None:
    """List repository blob paths via shallow blobless git tree (0 REST core quota) with REST fallback."""
    clone_url = f"https://github.com/{full_name}.git"
    tmp_dir = tempfile.mkdtemp(prefix="tmod_tree_")
    try:
        proc = subprocess.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--filter=blob:none",
                "--no-checkout",
                "--branch",
                branch,
                clone_url,
                tmp_dir,
            ],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if proc.returncode == 0:
            ls_proc = subprocess.run(
                ["git", "-C", tmp_dir, "ls-tree", "-r", "--name-only", "HEAD"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            if ls_proc.returncode == 0:
                return [line.strip() for line in ls_proc.stdout.splitlines() if line.strip()]
    except subprocess.SubprocessError:
        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # Fallback to GitHub REST Git Trees API
    tree_url = f"{GITHUB_API}/repos/{full_name}/git/trees/{quote(branch)}"
    tree_resp = request_with_backoff(
        session, tree_url, params={"recursive": "1"}, is_api=True
    )
    if tree_resp is None:
        return None
    tree_data = tree_resp.json()
    if tree_data.get("truncated"):
        return None
    return [
        item["path"]
        for item in tree_data.get("tree", [])
        if item.get("type") == "blob" and isinstance(item.get("path"), str)
    ]
def is_tmodloader_144_csproj(csproj_text: str) -> bool:
    lowered = csproj_text.lower()
    if "tmodloader.targets" in lowered:
        return True
    if "net6.0" in lowered or "net8.0" in lowered:
        return True
    return False


def evaluate_repository(
    session: requests.Session, repo: dict[str, Any]
) -> ModCandidate | None:
    full_name = repo["full_name"]
    branch = repo.get("default_branch") or "main"
    stars = int(repo.get("stargazers_count", 0))
    pushed_at = repo.get("pushed_at", "")
    html_url = repo.get("html_url", f"https://github.com/{full_name}")
    repo_desc = (repo.get("description") or "").strip()

    # Fast pre-check via raw.githubusercontent.com (consumes ZERO GitHub REST API quota!)
    build_txt = fetch_raw_text(session, full_name, branch, "build.txt")
    if not build_txt:
        return None

    build_meta = parse_build_txt(build_txt)
    display_name = build_meta.get("displayName", "").strip()
    author = build_meta.get("author", "").strip()
    version = build_meta.get("version", "").strip()
    if not display_name or not version:
        return None

    # Avoid Chinese-authored mods whose displayName/build.txt is already in Chinese
    if CJK_RE.search(display_name) or CJK_RE.search(repo_desc):
        return None

    blobs = list_repo_blobs(session, full_name, branch)
    if not blobs:
        return None

    if "build.txt" not in blobs:
        return None

    # Verify root .csproj targets tModLoader 1.4+ (1.4.4 standard)
    root_csprojs = [p for p in blobs if "/" not in p and p.endswith(".csproj")]
    if not root_csprojs:
        return None

    csproj_text = fetch_raw_text(session, full_name, branch, root_csprojs[0])
    if not csproj_text or not is_tmodloader_144_csproj(csproj_text):
        return None

    # Inspect Localization/ directory
    loc_files = [p for p in blobs if p.startswith("Localization/")]
    if not loc_files:
        return None

    # Reject if ANY zh-Hans file exists anywhere under Localization/
    for p in loc_files:
        rel_loc = p[len("Localization/") :]
        parts = rel_loc.split("/")
        if any(part.lower().startswith("zh-hans") or "zh-hans" in part.lower() for part in parts):
            return None

    # Direct Localization/en-US*.hjson files
    direct_en_hjson = sorted(
        p
        for p in loc_files
        if "/" not in p[len("Localization/") :]
        and p[len("Localization/") :].startswith("en-US")
        and p.endswith(".hjson")
    )
    if not direct_en_hjson:
        return None

    # Also ensure there are no nested en-US hjson files in subfolders that would be missed
    all_en_hjson = [
        p
        for p in loc_files
        if p.endswith(".hjson") and ("en-US" in p or "/en/" in p)
    ]
    if len(all_en_hjson) != len(direct_en_hjson):
        return None

    # Download and parse all en-US*.hjson files
    merged_tree: dict[str, Any] = {}
    for en_path in direct_en_hjson:
        raw_hjson = fetch_raw_text(session, full_name, branch, en_path)
        if not raw_hjson:
            return None
        try:
            parsed = hjson.loads(raw_hjson)
        except Exception:
            return None
        if not isinstance(parsed, dict) or has_non_string_leaf(parsed):
            return None
        merge_dicts(merged_tree, parsed)

    leaves = collect_leaf_strings(merged_tree)
    total_leaves = len(leaves)
    if not (30 <= total_leaves <= 300):
        return None

    non_empty_values = [val for _, val in leaves if val.strip()]
    non_empty_leaves = len(non_empty_values)
    # Require substantial real English text (not mostly blank auto-generated stubs)
    if non_empty_leaves < 25 or (non_empty_leaves / total_leaves) < 0.45:
        return None

    # Reject if English HJSON already contains Chinese characters
    cjk_entries = sum(1 for val in non_empty_values if CJK_RE.search(val))
    if cjk_entries > 0:
        return None

    internal_name = extract_internal_name(
        root_csprojs, direct_en_hjson, merged_tree, repo["name"]
    )
    if not internal_name or not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", internal_name):
        return None

    # Count entries containing Terraria formatting tags/placeholders (bonus for richness)
    tag_pattern = re.compile(
        r"\{\d+\}|\{\$[^}]+\}|\[(?:i|g|n|a)(?:/[^\]:]+)?:[^\]]+\]|\[c/[0-9a-fA-F]{6}:"
    )
    tagged_leaves = sum(1 for val in non_empty_values if tag_pattern.search(val))

    has_desc = "description.txt" in blobs or "description_workshop.txt" in blobs

    # Score candidate quality:
    # - 2025-2026 recency bonus
    # - Stars bonus
    # - High non-empty ratio & ideal translation volume (60-200)
    # - Presence of Terraria tags & description.txt
    year = int(pushed_at[:4]) if len(pushed_at) >= 4 and pushed_at[:4].isdigit() else 2024
    recency_bonus = 25.0 if year >= 2026 else (18.0 if year == 2025 else 5.0)
    star_bonus = min(30.0, stars * 2.5)
    completeness_bonus = (non_empty_leaves / total_leaves) * 20.0
    volume_bonus = 15.0 if 45 <= total_leaves <= 220 else 8.0
    richness_bonus = min(12.0, tagged_leaves * 1.5) + (5.0 if "description.txt" in blobs else 0.0)
    score = round(
        recency_bonus + star_bonus + completeness_bonus + volume_bonus + richness_bonus,
        2,
    )

    return ModCandidate(
        full_name=full_name,
        html_url=html_url,
        default_branch=branch,
        stars=stars,
        pushed_at=pushed_at,
        repo_description=repo_desc,
        internal_name=internal_name,
        display_name=display_name,
        author=author,
        version=version,
        has_description_txt=("description.txt" in blobs),
        en_files=direct_en_hjson,
        total_leaves=total_leaves,
        non_empty_leaves=non_empty_leaves,
        tagged_leaves=tagged_leaves,
        score=score,
    )


def search_candidates(session: requests.Session, target_pool: int = 8) -> list[ModCandidate]:
    queries = [
        ("tModLoader Localization language:C# pushed:>=2025-01-01", "stars"),
        ('tModLoader "build.txt" language:C# pushed:>=2025-01-01', "stars"),
        ("tModLoader 1.4.4 language:C# pushed:>=2025-01-01 stars:1..180", "stars"),
        ("topic:tmodloader language:C# pushed:>=2025-01-01 stars:2..150", "stars"),
        ("tModLoader mod language:C# pushed:>=2025-01-01 stars:2..120", "updated"),
    ]

    seen_repos: set[str] = set()
    candidates: list[ModCandidate] = []
    repos_inspected = 0

    for q, sort_by in queries:
        if len(candidates) >= target_pool or repos_inspected >= 80:
            break

        print(f"[SEARCH] Query='{q}' (sort={sort_by})")
        resp = request_with_backoff(
            session,
            f"{GITHUB_API}/search/repositories",
            params={"q": q, "sort": sort_by, "order": "desc", "per_page": 50},
            is_api=True,
        )
        time.sleep(3.5)  # Search API limit is 10 req/min unauthenticated
        if resp is None:
            continue

        items = resp.json().get("items", [])
        print(f"  -> Returned {len(items)} repositories")

        for repo in items:
            if len(candidates) >= target_pool or repos_inspected >= 80:
                break
            full_name = repo.get("full_name")
            if not full_name or full_name in seen_repos:
                continue
            if repo.get("fork") or repo.get("archived"):
                continue
            seen_repos.add(full_name)

            # Check if root build.txt exists before inspecting full tree
            branch = repo.get("default_branch") or "main"
            probe = fetch_raw_text(session, full_name, branch, "build.txt")
            if not probe:
                continue

            repos_inspected += 1
            print(f"  [CHECK #{repos_inspected}] Inspecting {full_name} (★{repo.get('stargazers_count', 0)}, pushed {repo.get('pushed_at', '')[:10]})...")
            cand = evaluate_repository(session, repo)
            if cand is not None:
                print(
                    f"    [MATCH] {cand.internal_name} ({cand.display_name}) | "
                    f"leaves={cand.total_leaves} (non-empty={cand.non_empty_leaves}, tagged={cand.tagged_leaves}) | score={cand.score}"
                )
                candidates.append(cand)

    candidates.sort(key=lambda c: (-c.score, -c.stars, c.pushed_at), reverse=False)
    return candidates


def write_shortlist(candidates: list[ModCandidate]) -> None:
    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
    top5 = candidates[:5]

    lines = [
        "# tModLoader 1.4.4 汉化候选 Mod 筛选清单 (Top 5)",
        "",
        "> 由 `src/discover.py` 通过 GitHub Search API 自动检索与硬性规则过滤生成。",
        "> 过滤条件：根目录含 `build.txt` + 1.4.4 `.csproj`、`Localization/` 含 `en-US*.hjson` 且**不含**任何 `zh-Hans` 本地化文件、合并英文叶子词条数在 `30 ~ 300` 之间且为纯正英文词条。",
        "",
        "## 候选排名总览",
        "",
        "| 排名 | Mod 内部名 | 显示名称 (`displayName`) | GitHub 仓库 | Stars | 最近推送 | 英文 HJSON 数 | 叶子词条总数 (非空/含标签) | 综合评分 |",
        "| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]

    for idx, c in enumerate(top5, start=1):
        clean_disp = CHAT_TAG_RE.sub(r"\1", c.display_name).replace("|", "\\|")
        lines.append(
            f"| #{idx} | `{c.internal_name}` | {clean_disp} | "
            f"[{c.full_name}]({c.html_url}) | ★ {c.stars} | {c.pushed_at[:10]} | "
            f"{len(c.en_files)} | **{c.total_leaves}** ({c.non_empty_leaves} / {c.tagged_leaves}) | **{c.score:.2f}** |"
        )

    lines.extend(["", "## 候选详情", ""])
    for idx, c in enumerate(top5, start=1):
        selected_badge = " ✅ **【已自动选定为本次精翻目标】**" if idx == 1 else ""
        lines.extend(
            [
                f"### #{idx} `{c.internal_name}` — {c.display_name}{selected_badge}",
                f"- **GitHub 仓库**：[{c.full_name}]({c.html_url})（默认分支：`{c.default_branch}`）",
                f"- **作者 / 版本**：`{c.author}` / `v{c.version}`",
                f"- **仓库简介**：{c.repo_description or '（无简介）'}",
                f"- **Stars / 最近更新**：★ {c.stars} / `{c.pushed_at}`",
                f"- **包含 `description.txt`**：{'是' if c.has_description_txt else '否'}",
                f"- **词条规模**：共 **{c.total_leaves}** 条叶子词条（非空有效词条 **{c.non_empty_leaves}** 条，含泰拉瑞亚专属标签/占位符 **{c.tagged_leaves}** 条）",
                "- **英文 HJSON 文件列表**：",
            ]
        )
        for fpath in c.en_files:
            lines.append(f"  - `{fpath}`")
        lines.append("")

    shortlist_md = CANDIDATES_DIR / "shortlist.md"
    shortlist_md.write_text("\n".join(lines), encoding="utf-8")

    shortlist_json = CANDIDATES_DIR / "shortlist.json"
    shortlist_json.write_text(
        json.dumps(
            {
                "selected": asdict(top5[0]),
                "shortlist": [asdict(c) for c in top5],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[OK] Wrote {shortlist_md} and {shortlist_json}")


def pull_selected_mod(session: requests.Session, selected: ModCandidate) -> Path:
    target_dir = RAW_MODS_DIR / selected.internal_name
    loc_dir = target_dir / "Localization"
    loc_dir.mkdir(parents=True, exist_ok=True)

    files_to_pull = ["build.txt"]
    if selected.has_description_txt:
        files_to_pull.append("description.txt")
    files_to_pull.extend(selected.en_files)

    for rel_path in files_to_pull:
        content = fetch_raw_text(
            session, selected.full_name, selected.default_branch, rel_path
        )
        if content is None:
            raise RuntimeError(f"Failed to download {rel_path} from {selected.full_name}")
        dest = target_dir / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Normalize line endings and write UTF-8 without BOM
        normalized = content.replace("\r\n", "\n").replace("\r", "\n")
        dest.write_text(normalized, encoding="utf-8")
        print(f"  [PULLED] {rel_path} -> {dest}")

    return target_dir


def main() -> int:
    session = requests.Session()
    session.headers.update(HEADERS)

    print("=== Phase 1: Discovering 1.4.4 tModLoader Mods on GitHub ===")
    candidates = search_candidates(session, target_pool=8)
    if len(candidates) < 5:
        print(
            f"[ERROR] Found only {len(candidates)} qualifying candidates (need at least 5 for shortlist.md).",
            file=sys.stderr,
        )
        return 1

    write_shortlist(candidates)
    selected = candidates[0]
    print(
        f"\n=== Pulling Rank #1 Mod: {selected.internal_name} ({selected.full_name}) ==="
    )
    target_dir = pull_selected_mod(session, selected)
    print(f"\n[DONE] Selected Mod pulled to: {target_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
