"""Curated Drive & Vault ETL engine for Gemini + Antigravity skills and 3-way parallel storage."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path
import random
import re
from typing import Any, Iterable
import pandas as pd


SUPPORTED_EXTENSIONS = {
    ".md",
    ".markdown",
    ".txt",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".sh",
    ".ps1",
    ".psm1",
    ".ipynb",
    ".csv",
    ".skill",
    ".stream",
}

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".Trash-0",
    ".ipynb_checkpoints",
    ".cache",
    "dist",
    "build",
    "_duplicates_archive",
    "COMPILED_BY_FILETYPE",
    "antigravity-browser-profile",
    "browser_recordings",
    "history",
}

SENSITIVE_FILENAME_PATTERNS = (
    "oauth_creds",
    "google_accounts",
    "bitlocker",
    "recovery key",
    "password",
    "credentials",
    "id_rsa",
    ".pem",
    ".key",
    "installation_id",
    "wallet",
    "zengo",
    "coinbase",
    "seed_phrase",
)

SKIP_CONCAT_DUMP_PREFIXES = (
    "02_antigravity_all_files_catalog",
    "04_all_",
    "05_all_",
    "06_all_",
    "07_all_",
    "08_all_",
    "09_all_",
    "10_all_",
    "11_all_",
    "all_compiled_",
)

GOOGLE_NATIVE_EXTENSIONS = {".gdoc", ".gsheet", ".gslides", ".gform", ".gdraw", ".gprj"}

ALL_CATEGORIES = (
    "skills",
    "knowledge",
    "class",
    "automation",
    "mcp",
    "tools",
    "models",
    "agents",
    "clusters",
)

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "skills": (
        "skill",
        "skill.md",
        "skills.md",
        ".skill",
        "slash command",
        "runbook",
        "gemini-skills",
        ".agents/skills",
        "skills.json",
    ),
    "mcp": (
        "mcp",
        "mcp_config",
        "mcpservers",
        "model context protocol",
        "streamable http",
        "stdio",
        "serverurl",
        "call_mcp_tool",
        "synaptic_mcp",
    ),
    "clusters": (
        "cluster",
        "clusters",
        "swarm",
        "worker pool",
        "multi-agent",
        "distributed",
        "shard",
        "topology",
        "mesh",
        "node pool",
        "multiplexed",
        "dual_bus",
        "3way matrix",
    ),
    "agents": (
        "agents.md",
        "agent.md",
        "gemini.md",
        "subagent",
        "orchestrator",
        "managed agent",
        "agent_config",
        "invoke_subagent",
        "autonomous agent",
        "agentic",
        "director",
        "locutus",
        "qenta",
    ),
    "automation": (
        "automation",
        "workflow",
        "hooks.json",
        "hook",
        "trigger",
        "cron",
        "schedule",
        "pipeline",
        "ci/cd",
        "batch",
        "powershell",
        "pwsh",
        "sync_",
        "deploy",
    ),
    "tools": (
        "function_declarations",
        "tools_declarations",
        "tools_registry",
        "function calling",
        "tool_call",
        "toolcodeexecution",
        "code_execution",
        "execute_code",
        "custom_tools",
        "custom tool",
    ),
    "models": (
        "gemini-4",
        "gemini-helium",
        "gemini-live",
        "gemini-omni",
        "neon",
        "carbon",
        "hydrogen",
        "gemma",
        "llama",
        "qwen",
        "deepseek",
        "lyria",
        "genie-4",
        "nano-banana",
        "fine-tun",
        "tuning",
        "avx2_ai_engine",
    ),
    "class": (
        "class ",
        "course",
        "lesson",
        "curriculum",
        "syllabus",
        "mastery",
        "lecture",
        "workshop",
        "tutorial",
        "handbook",
        "guidance",
    ),
    "knowledge": (
        "knowledge",
        "guide",
        "reference",
        "documentation",
        "architecture",
        "playbook",
        "overview",
        "manifest",
        "rag",
        "embedding",
        "vector_db",
    ),
}

DOMAIN_MARKERS = (
    "gemini",
    "antigravity",
    "agy",
    "aistudio",
    "google-genai",
    "@google/genai",
    "skill.md",
    "skills.md",
    "agents.md",
    "agent.md",
    "gemini.md",
    "mcp_config",
    "mcpservers",
    "plugin.json",
    "hooks.json",
    "subagent",
    "swarm",
    "interactions.create",
    "qenta",
    "locutus",
    "synaptic",
    "3way matrix",
)

SECRET_PATTERNS = (
    (re.compile(r"AIza[0-9A-Za-z\-_]{35}"), "[REDACTED_GOOGLE_API_KEY]"),
    (re.compile(r"AQ\.[0-9A-Za-z\-_]{30,}"), "[REDACTED_API_TOKEN]"),
    (re.compile(r"ya29\.[0-9A-Za-z\-_]+"), "[REDACTED_OAUTH_TOKEN]"),
    (re.compile(r"sk-[0-9A-Za-z\-_]{20,}"), "[REDACTED_SECRET_KEY]"),
    (
        re.compile(r"(Bearer\s+)[0-9A-Za-z\-_\.~+/]+=*", re.IGNORECASE),
        r"\1[REDACTED_BEARER_TOKEN]",
    ),
)

DEFAULT_SYSTEM_INSTRUCTION = (
    "You are an expert AI systems & self-improving engineering intelligence specialized "
    "in Google Gemini and Google Antigravity (AGY)—covering skills, knowledge bases, "
    "classes, automation pipelines, MCP servers, tools, models, hierarchical agents, "
    "and multi-agent synaptic clusters."
)


def discover_curated_drive_sources(mydrive_root: str | Path) -> list[Path]:
    """Return high-signal Gemini/Antigravity directories & files in MyDrive, avoiding personal/npm bloat."""
    base = Path(mydrive_root)
    if not base.exists():
        return []

    candidate_rel_paths = [
        "Antigravity_Gemini_Cloud_Vault",
        "Gemini_Sync/skills",
        "Gemini_Sync/antigravity/skills",
        "Gemini_Sync/antigravity/knowledge",
        "Gemini_Sync/scripts",
        "Gemini_Sync/setups ps",
        "Gemini_Sync/GEMINI.md",
        "Gemini_Sync/RECOVERY.md",
        "Gemini_CLI_Mastery_Docs",
        "QENTA-PRIME Project Sources",
        "Google AI Studio",
        "3way matrix/io",
        "skills",
        "workflows",
        "PowerShell",
        "HyperV_Architect",
        "UAO_Offline_Staging",
        "Anaconda google project/.antigravity",
        "Anaconda google project/antigravity",
        "Anaconda google project/.antigravity-core",
        "Anaconda google project/tensor-compute",
        "anacondAINDEX/AnacondaDocsBackend.ps1",
        "anacondAINDEX/INDEX.md",
        "Agent.md",
        "Building a Sovereign AI Kernel",
    ]
    found: list[Path] = []
    for rel in candidate_rel_paths:
        p = base / rel
        if p.exists() and not p.is_symlink():
            found.append(p)
    return found if found else [base]


@dataclass
class ChunkRecord:
    chunk_uid: str
    asset_id: str
    chunk_index: int
    title: str
    heading: str
    rel_path: str
    abs_path: str
    ext: str
    platform: str
    primary_category: str
    all_categories: list[str]
    raw_text: str
    user_prompt: str
    assistant_reply: str
    char_count: int
    est_tokens: int
    code_ratio: float
    heading_depth: int
    has_frontmatter: int
    json_valid: int
    has_dead_win_path: int
    sha256: str


@dataclass
class AssetRecord:
    asset_id: str
    title: str
    rel_path: str
    abs_path: str
    ext: str
    platform: str
    primary_category: str
    all_categories: list[str]
    char_count: int
    est_tokens: int
    chunk_count: int
    sha256: str
    summary: str = ""


@dataclass
class ETLResult:
    catalog_df: pd.DataFrame
    chunks_df: pd.DataFrame
    dataset_df: pd.DataFrame
    skipped_files: list[dict[str, str]] = field(default_factory=list)
    output_paths: dict[str, str] = field(default_factory=dict)


def scrub_secrets(text: str) -> str:
    cleaned = text
    for pattern, replacement in SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def is_sensitive_filename(fname: str) -> bool:
    low = fname.lower()
    return any(pat in low for pat in SENSITIVE_FILENAME_PATTERNS)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, flags=re.DOTALL)
    if not match:
        return {}, text
    raw_meta, body = match.group(1), match.group(2)
    meta: dict[str, str] = {}
    current_key: str | None = None
    for line in raw_meta.splitlines():
        kv = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
        if kv:
            current_key = kv.group(1).strip().lower()
            val = kv.group(2).strip().strip("'\"")
            meta[current_key] = "" if val in (">-", ">", "|", "|-") else val
        elif current_key and (line.startswith("  ") or line.startswith("\t")):
            addition = line.strip()
            meta[current_key] = (
                f"{meta[current_key]} {addition}".strip()
                if meta[current_key]
                else addition
            )
    return meta, body


def extract_notebook_text(raw_json: str) -> tuple[str, list[tuple[str, str]]]:
    nb = json.loads(raw_json)
    cells = nb.get("cells", [])
    rendered_parts: list[str] = []
    md_code_pairs: list[tuple[str, str]] = []
    last_markdown = ""

    for idx, cell in enumerate(cells):
        ctype = cell.get("cell_type", "")
        src = cell.get("source", [])
        text = "".join(src) if isinstance(src, list) else str(src)
        text = text.strip()
        if not text:
            continue
        if ctype == "markdown":
            rendered_parts.append(text)
            last_markdown = text
        elif ctype == "code":
            rendered_parts.append(f"```python\n{text}\n```")
            if last_markdown:
                md_code_pairs.append((last_markdown, text))
                last_markdown = ""
            else:
                md_code_pairs.append((f"Notebook step {idx + 1}", text))

    return "\n\n".join(rendered_parts), md_code_pairs


def detect_platform(rel_path: str, content_lower: str) -> str:
    signal = f"{rel_path.lower()}\n{content_lower[:8000]}"
    has_agy = any(
        k in signal
        for k in (
            "antigravity",
            "agy",
            ".agents/",
            "subagent",
            "swarm",
            "sidecar",
            "qenta",
            "locutus",
            "3way matrix",
        )
    )
    has_gemini = any(
        k in signal
        for k in (
            "gemini",
            "google-genai",
            "@google/genai",
            "aistudio",
            "interactions.create",
            "lyria",
            "genie-4",
            "bigquery",
            "gcloud",
        )
    )
    if has_agy and has_gemini:
        return "gemini+antigravity"
    if has_agy:
        return "antigravity"
    if has_gemini:
        return "gemini"
    return "general"


def classify_categories(
    rel_path: str, text: str, meta: dict[str, str]
) -> tuple[str, list[str]]:
    path_lower = rel_path.lower()
    fname = Path(rel_path).name.lower()
    sample = (
        f"{path_lower}\n{meta.get('name', '')} {meta.get('description', '')}\n"
        f"{text[:12000]}"
    ).lower()

    scores: dict[str, int] = {cat: 0 for cat in ALL_CATEGORIES}

    if fname in ("skill.md", "skills.md") or fname.endswith(".skill") or "/skills/" in path_lower:
        scores["skills"] += 12
    if "mcp" in fname or "/mcp/" in path_lower:
        scores["mcp"] += 12
    if fname in ("agents.md", "agent.md", "gemini.md", "plugin.json") or "/agents/" in path_lower:
        scores["agents"] += 10
    if (
        fname == "hooks.json"
        or fname.endswith(".ps1")
        or "/workflows/" in path_lower
        or "/automation/" in path_lower
        or "/scripts/" in path_lower
    ):
        scores["automation"] += 10
    if "/cluster" in path_lower or "swarm" in path_lower or "3way matrix" in path_lower:
        scores["clusters"] += 10
    if "/class" in path_lower or "mastery" in path_lower or "handbook" in path_lower:
        scores["class"] += 9
    if "/tools/" in path_lower or "custom_tools" in path_lower or "tools_" in fname:
        scores["tools"] += 10
    if "/models/" in path_lower or "ai_engine" in path_lower:
        scores["models"] += 9
    if "/docs/" in path_lower or "/knowledge/" in path_lower or "manifest" in fname:
        scores["knowledge"] += 8

    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in path_lower:
                scores[cat] += 4
            if kw in sample:
                scores[cat] += 2

    ranked = sorted(
        ((cat, score) for cat, score in scores.items() if score > 0),
        key=lambda item: (-item[1], item[0]),
    )
    if not ranked:
        return "knowledge", ["knowledge"]
    primary = ranked[0][0]
    matched = [cat for cat, score in ranked if score >= max(3, ranked[0][1] // 3)]
    return primary, matched


def is_domain_relevant(rel_path: str, text: str) -> bool:
    haystack = f"{rel_path}\n{text[:15000]}".lower()
    if any(marker in haystack for marker in DOMAIN_MARKERS):
        return True
    parts = {p.lower() for p in Path(rel_path).parts}
    taxonomy_dirs = set(ALL_CATEGORIES) | {
        "antigravity",
        "gemini",
        "workflows",
        "powershell",
        "living_repository",
    }
    return bool(parts & taxonomy_dirs)


def chunk_sections(
    text: str, max_chars: int = 4500, min_chars: int = 80
) -> list[tuple[str, str]]:
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading = "Overview"
    current_buf: list[str] = []

    for line in lines:
        heading_match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading_match and current_buf:
            sections.append((current_heading, current_buf))
            current_heading = heading_match.group(2).strip()
            current_buf = [line]
        else:
            if heading_match:
                current_heading = heading_match.group(2).strip()
            current_buf.append(line)
    if current_buf:
        sections.append((current_heading, current_buf))

    chunks: list[tuple[str, str]] = []
    for heading, buf in sections:
        block = "\n".join(buf).strip()
        if len(block) < min_chars:
            continue
        if len(block) <= max_chars:
            chunks.append((heading, block))
        else:
            paragraphs = block.split("\n\n")
            acc: list[str] = []
            acc_len = 0
            part_idx = 1
            for para in paragraphs:
                if len(para) > max_chars:
                    # Hard-slice very dense single-line JSON or minified blocks safely
                    for start in range(0, len(para), max_chars):
                        sub = para[start : start + max_chars]
                        if len(sub.strip()) >= min_chars:
                            chunks.append((f"{heading} (Segment {part_idx})", sub))
                            part_idx += 1
                    continue
                if acc and acc_len + len(para) + 2 > max_chars:
                    chunks.append((f"{heading} (Part {part_idx})", "\n\n".join(acc)))
                    part_idx += 1
                    acc = [para]
                    acc_len = len(para)
                else:
                    acc.append(para)
                    acc_len += len(para) + 2
            if acc and len("\n\n".join(acc).strip()) >= min_chars:
                label = f"{heading} (Part {part_idx})" if part_idx > 1 else heading
                chunks.append((label, "\n\n".join(acc)))

    if not chunks and len(text.strip()) >= 30:
        chunks.append(("Full Content", text.strip()[:max_chars]))
    return chunks


def _compute_structural_signals(
    ext: str, raw_chunk: str, has_frontmatter: bool
) -> tuple[float, int, int, int]:
    lines = raw_chunk.splitlines() or [raw_chunk]
    code_lines = 0
    in_fence = False
    max_heading = 0
    for ln in lines:
        s = ln.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            code_lines += 1
            continue
        if in_fence or ext in {".py", ".ts", ".tsx", ".js", ".jsx", ".sh", ".ps1", ".psm1"}:
            code_lines += 1
        hm = re.match(r"^(#{1,6})\s+", s)
        if hm:
            max_heading = max(max_heading, len(hm.group(1)))

    code_ratio = round(code_lines / max(1, len(lines)), 4)
    json_valid = 1
    if ext == ".json":
        try:
            json.loads(raw_chunk)
        except Exception:
            json_valid = 0
    has_dead_win_path = int(bool(re.search(r"[A-Za-z]:\\\\Users\\\\", raw_chunk)))
    return code_ratio, max_heading, json_valid, has_dead_win_path


def _iter_source_files(root: Path) -> Iterable[tuple[Path, str]]:
    if root.is_file():
        yield root, root.name
        return
    base_parent = root.parent
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            d
            for d in dirnames
            if d not in SKIP_DIRS
            and not d.startswith(".Trash")
            and not (Path(dirpath) / d).is_symlink()
        ]
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            if fpath.is_symlink():
                continue
            rel = str(fpath.relative_to(base_parent))
            yield fpath, rel


def run_drive_etl(
    source_roots: Iterable[str | Path],
    output_dir: str | Path = "/content/etl_workspace",
    strict_domain_filter: bool = False,
    max_file_bytes: int = 2 * 1024 * 1024,
    max_chunk_chars: int = 4500,
    val_ratio: float = 0.1,
    seed: int = 42,
    system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION,
) -> ETLResult:
    """Extract, classify, chunk, and export assets + fine-tuning splits."""
    out_root = Path(output_dir)
    organized_dir = out_root / "organized"
    datasets_dir = out_root / "datasets"
    organized_dir.mkdir(parents=True, exist_ok=True)
    datasets_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes: set[str] = set()
    records: list[AssetRecord] = []
    chunk_records: list[ChunkRecord] = []
    skipped: list[dict[str, str]] = []

    for raw_root in source_roots:
        root = Path(raw_root)
        if not root.exists():
            continue
        for fpath, rel_path in _iter_source_files(root):
            fname = fpath.name
            fname_low = fname.lower()
            ext = fpath.suffix.lower()

            if is_sensitive_filename(fname):
                skipped.append({"path": rel_path, "reason": "sensitive filename excluded"})
                continue
            if any(fname_low.startswith(pref) for pref in SKIP_CONCAT_DUMP_PREFIXES):
                skipped.append({"path": rel_path, "reason": "concatenated dump skipped"})
                continue
            if ext in GOOGLE_NATIVE_EXTENSIONS:
                skipped.append({"path": rel_path, "reason": f"Google shortcut ({ext})"})
                continue
            # Allow extensionless text/notebook files inside curated folders (e.g. AI Studio exports)
            if ext and ext not in SUPPORTED_EXTENSIONS:
                continue

            try:
                size = fpath.stat().st_size
            except OSError as exc:
                skipped.append({"path": rel_path, "reason": f"stat error: {exc}"})
                continue

            if size == 0 or size > max_file_bytes:
                skipped.append({"path": rel_path, "reason": f"size={size} out of bounds"})
                continue

            try:
                raw_bytes = fpath.read_bytes()
            except OSError as exc:
                skipped.append({"path": rel_path, "reason": f"read error: {exc}"})
                continue

            # Skip binary files (null bytes in first 4KB)
            if b"\x00" in raw_bytes[:4096]:
                skipped.append({"path": rel_path, "reason": "binary file skipped"})
                continue

            raw_text = scrub_secrets(raw_bytes.decode("utf-8", errors="replace"))
            nb_pairs: list[tuple[str, str]] = []
            is_json_notebook = ext == ".ipynb" or (
                not ext and raw_text.lstrip().startswith("{") and '"cells"' in raw_text[:2000]
            )
            if is_json_notebook:
                try:
                    raw_text, nb_pairs = extract_notebook_text(raw_text)
                    nb_pairs = [(scrub_secrets(m), scrub_secrets(c)) for m, c in nb_pairs]
                    ext = ".ipynb"
                except Exception:
                    pass

            if not raw_text.strip():
                continue

            if strict_domain_filter and not is_domain_relevant(rel_path, raw_text):
                continue

            digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
            if digest in seen_hashes:
                skipped.append({"path": rel_path, "reason": "duplicate sha256"})
                continue
            seen_hashes.add(digest)

            meta, body_text = parse_frontmatter(raw_text)
            has_fm = bool(meta)
            platform = detect_platform(rel_path, raw_text.lower())
            primary_cat, all_cats = classify_categories(rel_path, raw_text, meta)
            title = (
                meta.get("name")
                or (fpath.parent.name if fname.upper() == "SKILL.MD" else fpath.stem)
            )
            asset_id = f"{primary_cat}_{digest[:12]}"
            platform_label = platform.replace("+", " & ").title()

            # Build chunks for this asset
            asset_chunks: list[ChunkRecord] = []
            full_json_valid = 1
            if ext == ".json":
                try:
                    json.loads(raw_text)
                except Exception:
                    full_json_valid = 0

            if nb_pairs:
                raw_pairs = [
                    (re.sub(r"^#+\s*", "", m.strip())[:140] or f"Cell {i}", f"{m}\n\n```python\n{c}\n```", m, c)
                    for i, (m, c) in enumerate(nb_pairs, start=1)
                ]
                for idx, (heading, combined_raw, m_prompt, c_code) in enumerate(raw_pairs, start=1):
                    c_hash = hashlib.sha256(combined_raw.encode("utf-8")).hexdigest()
                    c_uid = f"chk_{c_hash[:16]}"
                    code_ratio, h_depth, _, win_dead = _compute_structural_signals(
                        ".ipynb", combined_raw, has_fm
                    )
                    u_prompt = (
                        f"[{platform_label} | {primary_cat} | {title}] "
                        f"Implement the Python notebook cell for:\n\n{m_prompt.strip()}"
                    )
                    a_reply = f"```python\n{c_code.strip()}\n```"
                    asset_chunks.append(
                        ChunkRecord(
                            chunk_uid=c_uid,
                            asset_id=asset_id,
                            chunk_index=idx,
                            title=title,
                            heading=heading,
                            rel_path=rel_path,
                            abs_path=str(fpath),
                            ext=ext or ".txt",
                            platform=platform,
                            primary_category=primary_cat,
                            all_categories=all_cats,
                            raw_text=combined_raw[:max_chunk_chars],
                            user_prompt=u_prompt,
                            assistant_reply=a_reply[:max_chunk_chars],
                            char_count=len(combined_raw),
                            est_tokens=max(1, len(combined_raw) // 4),
                            code_ratio=code_ratio,
                            heading_depth=h_depth,
                            has_frontmatter=int(has_fm),
                            json_valid=1,
                            has_dead_win_path=win_dead,
                            sha256=c_hash,
                        )
                    )
            else:
                sections = chunk_sections(body_text, max_chars=max_chunk_chars, min_chars=60)
                lang_map = {
                    ".py": "python",
                    ".ts": "typescript",
                    ".tsx": "tsx",
                    ".js": "javascript",
                    ".jsx": "jsx",
                    ".sh": "bash",
                    ".ps1": "powershell",
                    ".psm1": "powershell",
                    ".json": "json",
                    ".yaml": "yaml",
                    ".yml": "yaml",
                    ".toml": "toml",
                }
                fence_lang = lang_map.get(ext, "")
                for idx, (heading, sec_text) in enumerate(sections, start=1):
                    c_hash = hashlib.sha256(
                        f"{rel_path}::{idx}::{sec_text}".encode("utf-8")
                    ).hexdigest()
                    c_uid = f"chk_{c_hash[:16]}"
                    code_ratio, h_depth, _, win_dead = _compute_structural_signals(
                        ext, sec_text, has_fm
                    )
                    if idx == 1 and meta.get("description"):
                        u_prompt = (
                            f"Apply the {platform_label} {primary_cat} specification for "
                            f"'{title}' ({meta['description']}) — section '{heading}'."
                        )
                    elif fence_lang:
                        u_prompt = (
                            f"Provide or repair the {platform_label} {primary_cat} "
                            f"{fence_lang} implementation/configuration in `{rel_path}` ({heading})."
                        )
                    else:
                        u_prompt = (
                            f"Explain and execute the {platform_label} {primary_cat} "
                            f"architecture and guidance on '{heading}' from `{title}`."
                        )
                    a_reply = (
                        f"```{fence_lang}\n{sec_text.strip()}\n```"
                        if fence_lang and not sec_text.lstrip().startswith("```")
                        else sec_text.strip()
                    )
                    asset_chunks.append(
                        ChunkRecord(
                            chunk_uid=c_uid,
                            asset_id=asset_id,
                            chunk_index=idx,
                            title=title,
                            heading=heading[:160],
                            rel_path=rel_path,
                            abs_path=str(fpath),
                            ext=ext or ".txt",
                            platform=platform,
                            primary_category=primary_cat,
                            all_categories=all_cats,
                            raw_text=sec_text,
                            user_prompt=u_prompt,
                            assistant_reply=a_reply,
                            char_count=len(sec_text),
                            est_tokens=max(1, len(sec_text) // 4),
                            code_ratio=code_ratio,
                            heading_depth=h_depth,
                            has_frontmatter=int(has_fm),
                            json_valid=full_json_valid,
                            has_dead_win_path=win_dead,
                            sha256=c_hash,
                        )
                    )

            if not asset_chunks:
                continue

            record = AssetRecord(
                asset_id=asset_id,
                title=title,
                rel_path=rel_path,
                abs_path=str(fpath),
                ext=ext or ".txt",
                platform=platform,
                primary_category=primary_cat,
                all_categories=all_cats,
                char_count=len(raw_text),
                est_tokens=max(1, len(raw_text) // 4),
                chunk_count=len(asset_chunks),
                sha256=digest,
                summary=(
                    meta.get("description") or body_text.strip().splitlines()[0][:180]
                )
                if body_text.strip()
                else "",
            )
            records.append(record)
            chunk_records.extend(asset_chunks)

            dest_dir = organized_dir / primary_cat / platform
            dest_dir.mkdir(parents=True, exist_ok=True)
            safe_name = re.sub(r"[^A-Za-z0-9._\-]+", "_", rel_path)[:180]
            dest_file = dest_dir / (f"{safe_name}.md" if ext == ".ipynb" else safe_name)
            dest_file.write_text(raw_text, encoding="utf-8")

    catalog_df = pd.DataFrame([asdict(r) for r in records])
    chunks_df = pd.DataFrame([asdict(c) for c in chunk_records])

    dataset_rows = [
        {
            "chunk_uid": c.chunk_uid,
            "asset_id": c.asset_id,
            "category": c.primary_category,
            "platform": c.platform,
            "source_path": c.rel_path,
            "user": c.user_prompt,
            "assistant": c.assistant_reply,
        }
        for c in chunk_records
    ]
    dataset_df = pd.DataFrame(dataset_rows)

    catalog_csv = out_root / "catalog.csv"
    catalog_df.to_csv(catalog_csv, index=False)

    rng = random.Random(seed)
    shuffled = list(dataset_rows)
    rng.shuffle(shuffled)
    val_count = (
        max(1, int(len(shuffled) * val_ratio))
        if len(shuffled) >= 5 and val_ratio > 0
        else 0
    )
    val_items = shuffled[:val_count]
    train_items = shuffled[val_count:]

    gemini_train_path = datasets_dir / "gemini_sft_train.jsonl"
    gemini_val_path = datasets_dir / "gemini_sft_val.jsonl"
    messages_train_path = datasets_dir / "messages_sft_train.jsonl"
    messages_val_path = datasets_dir / "messages_sft_val.jsonl"

    def _write_splits(items: list[dict[str, Any]], gemini_path: Path, msg_path: Path) -> None:
        with (
            gemini_path.open("w", encoding="utf-8") as g_fh,
            msg_path.open("w", encoding="utf-8") as m_fh,
        ):
            for item in items:
                gemini_row = {
                    "systemInstruction": {
                        "role": "system",
                        "parts": [{"text": system_instruction}],
                    },
                    "contents": [
                        {"role": "user", "parts": [{"text": item["user"]}]},
                        {"role": "model", "parts": [{"text": item["assistant"]}]},
                    ],
                }
                msg_row = {
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": item["user"]},
                        {"role": "assistant", "content": item["assistant"]},
                    ],
                    "metadata": {
                        "chunk_uid": item["chunk_uid"],
                        "asset_id": item["asset_id"],
                        "category": item["category"],
                        "platform": item["platform"],
                        "source_path": item["source_path"],
                    },
                }
                g_fh.write(json.dumps(gemini_row, ensure_ascii=False) + "\n")
                m_fh.write(json.dumps(msg_row, ensure_ascii=False) + "\n")

    _write_splits(train_items, gemini_train_path, messages_train_path)
    _write_splits(val_items, gemini_val_path, messages_val_path)

    return ETLResult(
        catalog_df=catalog_df,
        chunks_df=chunks_df,
        dataset_df=dataset_df,
        skipped_files=skipped,
        output_paths={
            "organized_dir": str(organized_dir),
            "catalog_csv": str(catalog_csv),
            "gemini_sft_train": str(gemini_train_path),
            "gemini_sft_val": str(gemini_val_path),
            "messages_sft_train": str(messages_train_path),
            "messages_sft_val": str(messages_val_path),
        },
    )
