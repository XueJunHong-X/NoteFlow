"""生成 docs/demo/index.html —— NoteFlow v0.3.0 单文件交互演示页。

页面里的全部数据都来自本仓库的真实离线运行，不手工编造识别结果：

1. 主数据（T4 产物）：`python demo.py --mock --clean`，产出 2 篇笔记、课程索引、
   课程总览、清单与预处理图，页面 6 步直接嵌这些产物。
2. 双链：vault 只读审计（逐条解析 [[...]]）+ `python -m src.linker` 方案输出
   + `--refresh-links` 两次运行的幂等记录。
3. 坏链拒绝（P1-1）：对每个候选端点跑真实归档演练（organizer.archive_note），
   记录后端实际渲染结果、是否产生链接、vault 悬空链接数与越界文件检查。
4. 失败态（P1-3）：无 Key / 断网 / 扫描件模糊 / 超大文件各跑一次真实 CLI，
   记录退出码、中文提示、清单状态、failures.jsonl 与 vault 前后对比。

用法（在仓库根目录）：
    python docs/demo/build_demo_page.py                 # 全量重跑并生成页面
    python docs/demo/build_demo_page.py --reuse-data d.json   # 复用已采集的数据只重排页面

产物：docs/demo/index.html（单文件，内联 CSS/JS，无外链、无 API Key）。
本脚本只在生成页面时需要 Python；页面本身双击即可打开，不依赖 Python。
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]
DEMO_DIR = BASE_DIR / "docs" / "demo"
OUT_HTML = DEMO_DIR / "index.html"
PY = sys.executable

# 直接以脚本方式运行时，仓库根目录要先进 sys.path，才能 import src / config。
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 演练用的占位密钥：不是真实密钥，只为越过 require_api 闸门去复现网络/解析失败。
DRILL_KEY = "offline-drill-placeholder"
# 断网演练：指向本机已关闭的 discard 端口，连接会被立刻拒绝。
OFFLINE_BASE = "http://127.0.0.1:9/v1"
# 超大文件演练：子进程地址空间上限（KB）。仅用于触发真实的 MemoryError。
MEMORY_CAP_KB = 2_000_000

DEMO_LABEL = "演示数据，来自本地离线运行"

WIKILINK = re.compile(r"\[\[(?:(?P<stem>[^\]|#]+))?(?:#(?P<anchor>[^\]|]+))?(?:\|(?P<alias>[^\]]+))?\]\]")
HEADING_LINE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------


def run(cmd: list[str], *, env: dict[str, str] | None = None, timeout: int = 900) -> dict[str, Any]:
    """跑一条真实命令，返回命令、退出码与输出。"""
    started = time.time()
    proc = subprocess.run(
        cmd,
        cwd=str(BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return {
        "cmd": " ".join(cmd),
        "exit": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "seconds": round(time.time() - started, 2),
    }


def clean_env(**extra: str) -> dict[str, str]:
    """继承环境但清掉所有 NOTEFLOW_* 配置，避免本机配置污染演练。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("NOTEFLOW_")}
    env.update(extra)
    return env


def sanitize(text: str, work: Path) -> str:
    """把本机绝对路径与占位密钥换成中性占位，避免页面泄露本机目录。"""
    if not text:
        return text
    out = text.replace(str(work), "<工作目录>").replace(str(BASE_DIR), "<仓库>")
    out = out.replace(sys.prefix, "<运行环境>").replace(sys.executable, "<python>")
    out = out.replace(DRILL_KEY, "<占位密钥>")
    out = re.sub(r"(?:/tmp|/home|/Users|/opt|/var|/workspace)/[^\s\"',)\\]+", "<本机路径>", out)
    out = re.sub(r"[A-Za-z]:\\\\[^\s\"',)]+", "<本机路径>", out)
    return out


LOG_ENTRY = re.compile(r"^\d{2}:\d{2}:\d{2} \[(?P<level>[A-Z]+)\] (?P<logger>[\w.]+): (?P<message>.*)$")


def parse_log(text: str) -> list[dict[str, str]]:
    """把日志按条目切开：多行消息归到同一条，便于页面展示完整中文提示。"""
    entries: list[dict[str, str]] = []
    for line in (text or "").splitlines():
        match = LOG_ENTRY.match(line)
        if match:
            entries.append(
                {
                    "level": match.group("level"),
                    "logger": match.group("logger"),
                    "message": match.group("message"),
                }
            )
        elif entries:
            entries[-1]["message"] += "\n" + line
        else:
            entries.append({"level": "", "logger": "", "message": line})
    return entries


def error_messages(result: dict[str, Any]) -> list[str]:
    """取出一次运行里全部 ERROR 条目的完整消息。"""
    messages = []
    for entry in parse_log(result["stderr"] + result["stdout"]):
        if entry["level"] == "ERROR":
            messages.append(entry["message"].strip())
    return messages


def lines(text: str) -> list[str]:
    return [line for line in (text or "").splitlines()]


def thumb_data_uri(path: Path, width: int = 300, quality: int = 82) -> str:
    """把图片压成小尺寸 JPEG 并转 data URI（内联，页面不发任何请求）。"""
    from PIL import Image

    with Image.open(path) as img:
        img = img.convert("RGB")
        if img.width > width:
            height = round(img.height * width / img.width)
            img = img.resize((width, height), Image.LANCZOS)
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def image_size(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as img:
        return img.size


def read_vault(vault: Path) -> list[dict[str, Any]]:
    """只读扫描 vault：每篇笔记的相对路径、frontmatter、标题层级与原文。"""
    from src import organizer

    items: list[dict[str, Any]] = []
    for path in sorted(vault.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, body = organizer.split_frontmatter(text)
        items.append(
            {
                "rel": str(path.relative_to(vault)),
                "stem": path.stem,
                "title": str(meta.get("title") or path.stem),
                "type": str(meta.get("type") or ""),
                "course": str(meta.get("course") or ""),
                "subject": str(meta.get("subject") or ""),
                "source": str(meta.get("source") or ""),
                "tags": [str(tag) for tag in (meta.get("tags") or [])],
                "headings": [match.group(2).strip() for match in HEADING_LINE.finditer(body)],
                "markdown": text,
                "meta": {k: v for k, v in meta.items()},
            }
        )
    return items


def audit_links(vault: Path) -> dict[str, Any]:
    """只读审计：逐条解析 vault 里的 [[...]]，统计悬空链接。

    这里只做「目标是否存在」的核对，不生成、不改写任何链接；
    链接的生成与注入唯一归属 src/linker.py 与 src/markdown_gen.py。
    """
    items = read_vault(vault)
    stems = {item["stem"] for item in items}
    by_rel = {item["rel"]: item for item in items}
    links: list[dict[str, Any]] = []
    for item in items:
        for number, line in enumerate(item["markdown"].splitlines(), start=1):
            for match in WIKILINK.finditer(line):
                stem = (match.group("stem") or "").strip()
                anchor = (match.group("anchor") or "").strip()
                alias = (match.group("alias") or "").strip()
                if anchor and not stem:
                    resolved = anchor in item["headings"]
                    kind = "anchor"
                    target = f"#{anchor}"
                    resolved_to = item["rel"] if resolved else ""
                else:
                    resolved = stem in stems
                    kind = "note"
                    target = stem
                    resolved_to = next((rel for rel, other in by_rel.items() if other["stem"] == stem), "")
                links.append(
                    {
                        "source_rel": item["rel"],
                        "line": number,
                        "raw": match.group(0),
                        "kind": kind,
                        "target": target,
                        "alias": alias,
                        "resolved": resolved,
                        "resolved_to": resolved_to,
                    }
                )
    dangling = [link for link in links if not link["resolved"]]
    return {"links": links, "total": len(links), "dangling": len(dangling)}


def snapshot_tree(root: Path) -> list[str]:
    if not root.exists():
        return []
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())


# ---------------------------------------------------------------------------
# 1) 主数据：T4 真实离线产物
# ---------------------------------------------------------------------------


def collect_t4(work: Path) -> dict[str, Any]:
    out_dir = work / "t4"
    result = run([PY, "demo.py", "--mock", "--clean", "--out", str(out_dir)], env=clean_env())
    if result["exit"] != 0:
        raise SystemExit(f"demo.py --mock 失败（退出码 {result['exit']}）：\n{result['stderr']}")

    vault = out_dir / "vault"
    notes = read_vault(vault)
    audit = audit_links(vault)

    from src import organizer

    parsed: list[dict[str, Any]] = []
    for item in notes:
        if item["type"]:
            continue  # 索引/总览不是笔记
        note, meta = organizer.parse_markdown_note(vault / item["rel"])
        parsed.append(
            {
                "rel": item["rel"],
                "stem": item["stem"],
                "title": note["title"],
                "course": item["course"],
                "subject": item["subject"],
                "source": item["source"],
                "tags": note.get("tags") or [],
                "created": str(meta.get("created") or ""),
                "sections": note.get("sections") or [],
                "arrows": note.get("arrows") or [],
                "headings": item["headings"],
                "markdown": item["markdown"],
            }
        )

    manifests = []
    for path in sorted((out_dir / "manifests").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        pages = data.get("pages") or []
        manifests.append(
            {
                "file": path.name,
                "source_file": data.get("source_file"),
                "source_size": data.get("source_size"),
                "source_sha256": data.get("source_sha256"),
                "source_type": data.get("source_type"),
                "recognition_mode": data.get("recognition_mode"),
                "pages_total": data.get("pages_total"),
                "pages_ok": data.get("pages_ok"),
                "pages_failed": data.get("pages_failed"),
                "status": data.get("status"),
                "model": pages[0].get("model") if pages else "",
                "app_version": data.get("app_version"),
                "pages": [
                    {
                        "index": page.get("index"),
                        "status": page.get("status"),
                        "confidence": page.get("confidence"),
                        "model": page.get("model"),
                        "note": Path(str(page.get("note") or "")).name,
                    }
                    for page in pages
                ],
            }
        )
    manifests.sort(key=lambda item: str(item["source_file"]))

    sources = []
    for manifest in manifests:
        stem = Path(str(manifest["source_file"])).stem
        original = BASE_DIR / "tests" / "sample_images" / str(manifest["source_file"])
        preprocessed = out_dir / "preprocessed" / stem / f"{stem}.jpg"
        width, height = image_size(original)
        pre_width, pre_height = image_size(preprocessed)
        sources.append(
            {
                "name": manifest["source_file"],
                "size": manifest["source_size"],
                "sha256": manifest["source_sha256"],
                "width": width,
                "height": height,
                "thumb": thumb_data_uri(original),
                "preprocessed_name": preprocessed.name,
                "preprocessed_size": preprocessed.stat().st_size,
                "preprocessed_width": pre_width,
                "preprocessed_height": pre_height,
                "preprocessed_thumb": thumb_data_uri(preprocessed),
                "manifest": manifest,
            }
        )

    index_note = next((item for item in notes if item["type"] == "moc" and item["rel"].endswith("索引.md")), None)
    overview = next((item for item in notes if item["type"] == "moc" and item["rel"].endswith("课程总览.md")), None)

    log_lines = [sanitize(line, work) for line in lines(result["stdout"]) if line.strip()]

    return {
        "demo": {
            "cmd": "python demo.py --mock --clean",
            "exit": result["exit"],
            "seconds": result["seconds"],
            "log": log_lines,
        },
        "vault_files": [item["rel"] for item in notes],
        "notes": parsed,
        "index": index_note,
        "overview": overview,
        "manifests": manifests,
        "sources": sources,
        "audit": audit,
        "t4_dir": out_dir,
    }


# ---------------------------------------------------------------------------
# 2) 双链：方案输出与刷新幂等
# ---------------------------------------------------------------------------


def collect_links(work: Path, t4: dict[str, Any]) -> dict[str, Any]:
    vault = t4["t4_dir"] / "vault"
    plan = run([PY, "-m", "src.linker", str(vault)], env=clean_env())
    plan_lines = [sanitize(line, work) for line in lines(plan["stdout"]) if line.strip()]
    plan_log = [sanitize(line, work) for line in lines(plan["stderr"]) if "冷启动" in line]

    refresh_dir = work / "refresh"
    if refresh_dir.exists():
        shutil.rmtree(refresh_dir)
    shutil.copytree(t4["t4_dir"], refresh_dir)
    first = run([PY, "main.py", "--refresh-links", "--output-dir", str(refresh_dir)], env=clean_env())
    second = run([PY, "main.py", "--refresh-links", "--output-dir", str(refresh_dir)], env=clean_env())

    def pick(result: dict[str, Any]) -> str:
        for line in lines(result["stderr"]) + lines(result["stdout"]):
            if "双链全量刷新完成" in line:
                return sanitize(line.split("] ")[-1], work)
        return ""

    return {
        "plan_stdout": plan_lines,
        "plan_log": plan_log,
        "refresh": [
            {"run": 1, "exit": first["exit"], "log": pick(first)},
            {"run": 2, "exit": second["exit"], "log": pick(second)},
        ],
    }


# ---------------------------------------------------------------------------
# 3) 坏链拒绝（P1-1）：真实归档演练
# ---------------------------------------------------------------------------

PROBES: list[dict[str, str]] = [
    {
        "id": "missing",
        "kind": "端点不存在",
        "target": "Limits Notes",
        "expect": "reject",
        "rule": "R2",
    },
    {
        "id": "case",
        "kind": "大小写不匹配",
        "target": "calculus - limits",
        "expect": "reject",
        "rule": "R3",
    },
    {
        "id": "escape",
        "kind": "路径越界",
        "target": "../../etc/passwd",
        "expect": "reject",
        "rule": "R1",
    },
    {
        "id": "meaningless",
        "kind": "端点无意义",
        "target": "$x^2$",
        "expect": "reject",
        "rule": "R4",
    },
    {
        "id": "control",
        "kind": "对照：正确端点",
        "target": "Calculus - Limits",
        "expect": "accept",
        "rule": "R5",
    },
]

DRILL_BODY = "本篇是坏链演练输入，正文提到 Calculus - Limits 与 Light reaction。"


def bad_link_drills(work: Path, t4: dict[str, Any]) -> dict[str, Any]:
    from config import Settings
    from src import linker, markdown_gen, organizer

    base_settings = Settings.from_env()
    records: list[dict[str, Any]] = []

    for probe in PROBES:
        target = probe["target"]
        drill_dir = work / f"badlink_{probe['id']}"
        if drill_dir.exists():
            shutil.rmtree(drill_dir)
        shutil.copytree(t4["t4_dir"], drill_dir)

        settings = Settings.from_env()
        settings.output_dir = drill_dir
        settings.vault_root = str(drill_dir / "vault")

        note = {
            "title": "坏链演练笔记",
            "sections": [
                {
                    "heading": "演练说明",
                    "level": 1,
                    "content": DRILL_BODY,
                    "highlights": [],
                    "subsections": [],
                }
            ],
            "arrows": [{"from": "Light reaction", "to": target, "relation": "演练"}],
            "tags": ["演练"],
        }
        meta = {
            "source": f"drill_{probe['id']}.png",
            "source_type": "image",
            "created": "2026-12-21T00:00:00",
            "course": "未分类",
            "subject": "未分类",
        }

        before_outside = snapshot_tree(drill_dir)
        archived = organizer.archive_note(note, meta, settings)
        after_outside = snapshot_tree(drill_dir)

        text = Path(archived).read_text(encoding="utf-8")
        arrow_lines = [line for line in text.splitlines() if line.startswith("- ")]
        audit = audit_links(drill_dir / "vault")

        # 关联概念里实际渲染出来的链接，以及它们能不能解析到真实文件
        resolved_by_raw = {link["raw"]: link for link in audit["links"]}
        arrow_links = []
        for line in arrow_lines:
            for match in WIKILINK.finditer(line):
                detail = resolved_by_raw.get(match.group(0), {})
                arrow_links.append(
                    {
                        "raw": match.group(0),
                        "stem": (match.group("stem") or "").strip(),
                        "alias": (match.group("alias") or "").strip(),
                        "resolved": bool(detail.get("resolved")),
                        "resolved_to": detail.get("resolved_to", ""),
                    }
                )

        # 这条端点有没有被渲染成 [[...]]？只看端点文本是否出现在某个链接的目标或展示文字里。
        endpoint_linked = any(
            link["alias"] == target or link["stem"] == target for link in arrow_links
        )

        new_files = sorted(set(after_outside) - set(before_outside))
        outside_vault = [name for name in new_files if not name.startswith("vault/")]

        records.append(
            {
                "id": probe["id"],
                "kind": probe["kind"],
                "target": target,
                "expect": probe["expect"],
                "rule": probe["rule"],
                "backend": {
                    "is_meaningful_endpoint": markdown_gen.is_meaningful_endpoint(target),
                    "is_concept": linker.is_concept(target, base_settings),
                    "normalize_key": linker.normalize_key(target),
                    "render_endpoint_no_plan": markdown_gen._render_endpoint(target, None, None),
                    "arrow_lines": arrow_lines,
                    "arrow_links": arrow_links,
                    "endpoint_linked": endpoint_linked,
                    "audit_total": audit["total"],
                    "audit_dangling": audit["dangling"],
                    "new_files": new_files,
                    "outside_vault_files": outside_vault,
                    "archived_note": Path(archived).name,
                },
            }
        )

    vault_stems = sorted({item["stem"] for item in read_vault(t4["t4_dir"] / "vault")})
    headings = {}
    for item in read_vault(t4["t4_dir"] / "vault"):
        if item["type"]:
            continue
        headings[item["stem"]] = item["headings"]

    return {
        "probes": records,
        "vault_stems": vault_stems,
        "note_headings": headings,
        "drill_body": DRILL_BODY,
        "settings": {
            "link_min_notes": base_settings.link_min_notes,
            "link_min_score": base_settings.link_min_score,
            "link_max_per_note": base_settings.link_max_per_note,
            "concept_min_len": base_settings.concept_min_len,
            "concept_max_len": base_settings.concept_max_len,
            "max_image_side": base_settings.max_image_side,
        },
    }


# ---------------------------------------------------------------------------
# 4) 失败态（P1-3）：四种失败各跑一次真实 CLI
# ---------------------------------------------------------------------------


class _StubServer:
    """本地桩服务：模拟「模型对模糊扫描件给不出可用结果」。

    - mode="empty"：返回 200 但内容为空 → 触发真实的「模型返回内容为空」失败；
    - mode="text" ：返回 200 但内容不是 JSON → 触发真实的「待校对」兜底。
    桩只监听 127.0.0.1，不调用任何真实模型，也不产生费用。
    """

    def __init__(self, mode: str) -> None:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        payload = "" if mode == "empty" else "（本地桩服务：模拟模糊扫描件下模型返回的不可解析文本）"
        body = json.dumps({"choices": [{"message": {"content": payload}}]}, ensure_ascii=False).encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - http.server 约定
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:  # 静默
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "_StubServer":
        self._thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self._server.shutdown()
        self._server.server_close()


def _make_blurry(source: Path, target: Path) -> None:
    """把样例图做高斯模糊，得到「扫描件过于模糊」的输入。"""
    import cv2
    import numpy as np

    image = cv2.imread(str(source), cv2.IMREAD_UNCHANGED)
    if image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / 255.0
        rgb = image[:, :, :3].astype(np.float32)
        image = (rgb * alpha + 255 * (1 - alpha)).astype(np.uint8)
    blurred = cv2.GaussianBlur(image, (0, 0), sigmaX=28, sigmaY=28)
    target.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(target), blurred)


def _make_reencoded(source: Path, target: Path) -> None:
    """把样例图重新编码成 JPEG：内容摘要变化（不会被去重跳过），stem 保持不变。"""
    import cv2
    import numpy as np

    image = cv2.imread(str(source), cv2.IMREAD_UNCHANGED)
    if image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / 255.0
        rgb = image[:, :, :3].astype(np.float32)
        image = (rgb * alpha + 255 * (1 - alpha)).astype(np.uint8)
    target.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(target), image, [int(cv2.IMWRITE_JPEG_QUALITY), 88])


def _make_huge(target: Path, width: int = 12000, height: int = 8000) -> None:
    """生成一张真实的大文件（噪声 JPEG，约 90 MB / 9600 万像素）。"""
    import cv2
    import numpy as np

    array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    target.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(target), array, [int(cv2.IMWRITE_JPEG_QUALITY), 92])


WINDOWS_MEMORY_CAP_KB = 1024 * 1024

# Windows 没有 ulimit -v；用 Job Object 限制子进程提交内存，在同一进程内跑 main.py 触发真实 MemoryError。
_WINDOWS_MEMCAP_CODE = r"""
import ctypes, os, runpy, sys
from ctypes import wintypes as w

class BasicLimits(ctypes.Structure):
    _fields_ = [
        ('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
        ('LimitFlags', w.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
        ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', w.DWORD),
        ('Affinity', ctypes.c_size_t), ('PriorityClass', w.DWORD), ('SchedulingClass', w.DWORD),
    ]

class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        'ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
        'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount',
    )]

class ExtLimits(ctypes.Structure):
    _fields_ = [
        ('BasicLimitInformation', BasicLimits), ('IoInfo', IoCounters),
        ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
        ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t),
    ]

cap_bytes = int(sys.argv[1]) * 1024
sys.argv = ['main.py'] + sys.argv[2:]
sys.path.insert(0, os.getcwd())
k32 = ctypes.windll.kernel32
k32.CreateJobObjectW.restype = w.HANDLE
k32.GetCurrentProcess.restype = w.HANDLE
k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
job = k32.CreateJobObjectW(None, None)
info = ExtLimits()
info.BasicLimitInformation.LimitFlags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
info.ProcessMemoryLimit = cap_bytes
if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
    raise ctypes.WinError()
if not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
    raise ctypes.WinError()
runpy.run_path('main.py', run_name='__main__')
"""


def _friendly_from_failure(failure: dict[str, Any] | None) -> str:
    """把 failures.jsonl 里记录的真实异常交给产品自己的 friendly_error 映射。"""
    if not failure:
        return ""
    from src import controller

    raw = str(failure.get("error") or "")
    name, _, message = raw.partition(": ")
    if name == "MemoryError":
        exc: Exception = MemoryError(message)
    elif name == "RecognitionError":
        from src.recognizer import RecognitionError

        exc = RecognitionError(message)
    else:
        exc = RuntimeError(message or raw)
    return controller.friendly_error(exc)


def _failure_record(
    result: dict[str, Any],
    work: Path,
    *,
    vault_before: list[str],
    vault_after: list[str],
    manifest: dict[str, Any] | None,
    failures: list[dict[str, Any]],
) -> dict[str, Any]:
    log = [sanitize(line, work) for line in lines(result["stderr"]) + lines(result["stdout"]) if line.strip()]
    return {
        "cmd": sanitize(result["cmd"], work),
        "exit": result["exit"],
        "seconds": result["seconds"],
        "log": log,
        "errors": [sanitize(message, work) for message in error_messages(result)],
        "friendly_error": _friendly_from_failure(failures[0] if failures else None),
        "manifest": manifest,
        "failures": [
            {
                "stage": item.get("stage"),
                "page": item.get("page"),
                "source": Path(str(item.get("source") or "")).name,
                "error": sanitize(str(item.get("error") or ""), work),
            }
            for item in failures
        ],
        "vault_before": vault_before,
        "vault_after": vault_after,
        "vault_unchanged": vault_before == vault_after,
    }


def _read_failures(output_dir: Path) -> list[dict[str, Any]]:
    path = output_dir / "failures.jsonl"
    if not path.is_file():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def _read_manifests(output_dir: Path) -> list[dict[str, Any]]:
    items = []
    for path in sorted((output_dir / "manifests").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        pages = data.get("pages") or []
        items.append(
            {
                "source_file": data.get("source_file"),
                "status": data.get("status"),
                "pages_total": data.get("pages_total"),
                "pages_ok": data.get("pages_ok"),
                "pages_failed": data.get("pages_failed"),
                "recognition_mode": data.get("recognition_mode"),
                "model": pages[0].get("model") if pages else "",
            }
        )
    return items


def failure_drills(work: Path, t4: dict[str, Any]) -> list[dict[str, Any]]:
    sample = BASE_DIR / "tests" / "sample_images" / "sample_note_01.png"
    t4_vault = t4["t4_dir"] / "vault"
    baseline_vault = snapshot_tree(t4_vault)
    cards: list[dict[str, Any]] = []

    # ---- F1 无 Key ---------------------------------------------------------
    f1_in = work / "f1_in"
    f1_out = work / "f1_out"
    if f1_out.exists():
        shutil.rmtree(f1_out)
    shutil.copytree(t4["t4_dir"], f1_out)
    _make_reencoded(sample, f1_in / "drill_nokey_01.jpg")
    result = run(
        [PY, "main.py", "--once", "--watch-dir", str(f1_in), "--output-dir", str(f1_out)],
        env=clean_env(),
    )
    cards.append(
        {
            "id": "nokey",
            "title": "无 Key",
            "trigger": "不设置 NOTEFLOW_API_KEY，直接运行真实识别入口（main.py --once）。",
            "reason": "未配置 API Key，识别入口在开跑前就拦下，不产生任何模型调用与费用。",
            "product_message": "\n".join(error_messages(result)),
            "exit_action": "在项目根目录 .env 写入 NOTEFLOW_API_KEY=…，或改用 --mock（离线示例）/ --dry-run（只做预处理）。",
            "keep": "vault 前后一致（%d 个文件），没有任何笔记被改动或删除。" % len(baseline_vault),
            "evidence": _failure_record(
                result,
                work,
                vault_before=baseline_vault,
                vault_after=snapshot_tree(f1_out / "vault"),
                manifest=None,
                failures=[],
            ),
        }
    )

    # ---- F2 断网 -----------------------------------------------------------
    f2_in = work / "f2_in"
    f2_out = work / "f2_out"
    if f2_out.exists():
        shutil.rmtree(f2_out)
    shutil.copytree(t4["t4_dir"], f2_out)
    _make_reencoded(sample, f2_in / "drill_offline_01.jpg")
    result = run(
        [PY, "main.py", "--once", "--watch-dir", str(f2_in), "--output-dir", str(f2_out)],
        env=clean_env(NOTEFLOW_API_KEY=DRILL_KEY, NOTEFLOW_API_BASE=OFFLINE_BASE),
    )
    failures = _read_failures(f2_out)
    f2_record = _failure_record(
        result,
        work,
        vault_before=baseline_vault,
        vault_after=snapshot_tree(f2_out / "vault"),
        manifest=next((m for m in _read_manifests(f2_out) if m["source_file"] == "drill_offline_01.jpg"), None),
        failures=failures,
    )
    cards.append(
        {
            "id": "offline",
            "title": "断网",
            "trigger": "把接口地址指向本机已关闭的端口（%s），真实发起请求并按产品默认重试 2 次。" % OFFLINE_BASE,
            "reason": "接口不可达：重试 2 次后放弃，本页失败并留痕，其余笔记不受影响。",
            "product_message": f2_record["friendly_error"],
            "exit_action": "检查网络与接口地址后重跑该文件；已完成页保留在 vault，不需要整批重来。",
            "keep": "vault 前后一致（%d 个文件）；失败页只写 failures.jsonl 一行。" % len(baseline_vault),
            "evidence": f2_record,
        }
    )

    # ---- F3 扫描件模糊 -----------------------------------------------------
    f3_in = work / "f3_in"
    f3_out = work / "f3_out"
    if f3_out.exists():
        shutil.rmtree(f3_out)
    shutil.copytree(t4["t4_dir"], f3_out)
    _make_blurry(sample, f3_in / "blurry_scan_01.png")
    with _StubServer("empty") as stub:
        result = run(
            [PY, "main.py", "--once", "--watch-dir", str(f3_in), "--output-dir", str(f3_out)],
            env=clean_env(
                NOTEFLOW_API_KEY=DRILL_KEY,
                NOTEFLOW_API_BASE=f"http://127.0.0.1:{stub.port}/v1",
            ),
        )
    failures = _read_failures(f3_out)
    f3_record = _failure_record(
        result,
        work,
        vault_before=baseline_vault,
        vault_after=snapshot_tree(f3_out / "vault"),
        manifest=next((m for m in _read_manifests(f3_out) if m["source_file"] == "blurry_scan_01.png"), None),
        failures=failures,
    )
    # 补充分支：模型返回不可解析文本时，产品降级为「待校对」笔记，不丢这一页
    f3b_in = work / "f3b_in"
    f3b_out = work / "f3b_out"
    if f3b_out.exists():
        shutil.rmtree(f3b_out)
    shutil.copytree(t4["t4_dir"], f3b_out)
    _make_blurry(sample, f3b_in / "blurry_scan_01.png")
    with _StubServer("text") as stub:
        result_b = run(
            [PY, "main.py", "--once", "--watch-dir", str(f3b_in), "--output-dir", str(f3b_out)],
            env=clean_env(
                NOTEFLOW_API_KEY=DRILL_KEY,
                NOTEFLOW_API_BASE=f"http://127.0.0.1:{stub.port}/v1",
            ),
        )
    fallback_note = ""
    for path in sorted((f3b_out / "vault").rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if "待校对" in text:
            fallback_note = text
            break
    cards.append(
        {
            "id": "blurry",
            "title": "扫描件模糊",
            "trigger": "把样例图做高斯模糊（σ=28）后送进真实链路；本地桩服务（127.0.0.1）返回空内容，模拟「模型对模糊扫描件给不出可用结果」。未调用任何真实模型。",
            "reason": "模型没有返回可用内容，这一页按失败处理并留痕；已完成页与 vault 里的旧笔记都不受影响。",
            "product_message": f3_record["friendly_error"],
            "exit_action": "重拍或提高清晰度后只重跑这一页；也可以在 Obsidian 里人工补录。",
            "keep": "vault 前后一致（%d 个文件）；失败页只写 failures.jsonl 一行。" % len(baseline_vault),
            "evidence": f3_record,
            "extra": {
                "title": "补充分支：模型返回不可解析文本",
                "note": "同一张模糊图改由桩服务返回非 JSON 文本时，产品不丢这一页：降级为「待校对」笔记并保留原始输出。",
                "exit": result_b["exit"],
                "fallback_markdown": sanitize(fallback_note, work),
                "stub_note": "原始识别输出里的文本来自本地桩服务，不是真实模型输出。",
            },
        }
    )

    # ---- F4 超大文件 -------------------------------------------------------
    f4_in = work / "f4_in"
    f4_out = work / "f4_out"
    f4b_out = work / "f4b_out"
    for path in (f4_out, f4b_out):
        if path.exists():
            shutil.rmtree(path)
    huge = f4_in / "huge_scan_01.jpg"
    if not huge.exists():
        _make_huge(huge)
    huge_size = huge.stat().st_size
    huge_width, huge_height = image_size(huge)

    # F4a：内存充足时先看产品的第一道降级（最长边压到 max_image_side）
    dry = run(
        [PY, "main.py", "--once", "--dry-run", "--watch-dir", str(f4_in), "--output-dir", str(f4_out)],
        env=clean_env(),
    )
    preprocessed = next(iter(sorted((f4_out / "preprocessed").rglob("*.jpg"))), None)
    pre_size = image_size(preprocessed) if preprocessed else (0, 0)
    pre_bytes = preprocessed.stat().st_size if preprocessed else 0

    # F4b：地址空间上限触发真实 MemoryError；同批里放一个正常文件验证「不丢已完成页」
    f4b_in = work / "f4b_in"
    _make_reencoded(sample, f4b_in / "sample_note_01.jpg")
    shutil.copy2(huge, f4b_in / huge.name)
    if os.name == "nt":
        cap_desc = "%d MB 进程内存上限（Windows Job Object）" % (WINDOWS_MEMORY_CAP_KB // 1024)
        capped = run(
            [
                PY,
                "-c",
                _WINDOWS_MEMCAP_CODE,
                str(WINDOWS_MEMORY_CAP_KB),
                "--once",
                "--mock",
                "--watch-dir",
                str(f4b_in),
                "--output-dir",
                str(f4b_out),
            ],
            env=clean_env(),
        )
        capped["cmd"] = (
            "%s -c <Job Object 内存上限封装> main.py --once --mock --watch-dir %s --output-dir %s"
            % (PY, f4b_in, f4b_out)
        )
    else:
        cap_desc = "%d MB 地址空间上限" % (MEMORY_CAP_KB // 1000)
        capped = run(
            [
                "bash",
                "-c",
                "ulimit -v %d; exec %s main.py --once --mock --watch-dir %s --output-dir %s"
                % (MEMORY_CAP_KB, shlex.quote(PY), shlex.quote(str(f4b_in)), shlex.quote(str(f4b_out))),
            ],
            env=clean_env(),
        )
    failures = _read_failures(f4b_out)
    manifests = _read_manifests(f4b_out)
    f4_record = _failure_record(
        capped,
        work,
        vault_before=[],
        vault_after=snapshot_tree(f4b_out / "vault"),
        manifest=next((m for m in manifests if m["source_file"] == huge.name), None),
        failures=failures,
    )
    f4_record["manifests"] = manifests
    cards.append(
        {
            "id": "huge",
            "title": "超大文件",
            "trigger": "一张 %.1f MB / %d×%d（约 %d 万像素）的真实大图；先看内存充足时的降级，再在子进程加 %s触发真实 MemoryError。"
            % (huge_size / 1e6, huge_width, huge_height, round(huge_width * huge_height / 10000), cap_desc),
            "reason": "单页体积过大导致内存不足，这一页失败并留痕；同批已完成的页照常归档。",
            "product_message": f4_record["friendly_error"],
            "exit_action": "减少同时处理的文件、用 --max-pages 分批，或先压缩后重跑；已完成页保留。",
            "keep": "同批的正常文件照常归档（成功 %d 页，vault 里留下 %d 个 Markdown 文件），失败页只写 failures.jsonl 一行。"
            % (
                sum(int(item.get("pages_ok") or 0) for item in manifests),
                len([name for name in snapshot_tree(f4b_out / "vault") if name.endswith(".md")]),
            ),
            "evidence": f4_record,
            "extra": {
                "title": "内存充足时的第一道降级（--dry-run 真实运行）",
                "note": "同一张大图在内存充足时不会被整页塞进模型：预处理先把最长边压到 %d px。" % pre_size[0],
                "exit": dry["exit"],
                "preprocessed": "%d×%d，%.0f KB" % (pre_size[0], pre_size[1], pre_bytes / 1024),
                "original": "%d×%d，%.1f MB" % (huge_width, huge_height, huge_size / 1e6),
            },
        }
    )

    return cards


def _first_error_line(result: dict[str, Any]) -> str:
    """兼容旧调用：取第一条 ERROR 消息。"""
    messages = error_messages(result)
    return messages[0] if messages else ""


# ---------------------------------------------------------------------------
# 5) 复习卡：从真实产物按固定规则派生
# ---------------------------------------------------------------------------


def review_cards(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """复习卡 = 章节标题做问题、章节正文与重点做答案。

    规则固定、由本页从真实归档 Markdown（organizer.parse_markdown_note）派生，
    不是模型识别结果，也不是产品内置功能。
    """
    cards: list[dict[str, Any]] = []
    for note in notes:
        for section in note["sections"]:
            heading = str(section.get("heading") or "").strip()
            if not heading:
                continue
            content = [line for line in str(section.get("content") or "").splitlines() if line.strip()]
            highlights = [str(item) for item in (section.get("highlights") or []) if str(item).strip()]
            cards.append(
                {
                    "note_title": note["title"],
                    "note_rel": note["rel"],
                    "heading": heading,
                    "question": heading,
                    "answer": content,
                    "highlights": highlights,
                }
            )
    return cards


# ---------------------------------------------------------------------------
# 6) 页面渲染
# ---------------------------------------------------------------------------


def build_payload(work: Path) -> dict[str, Any]:
    t4 = collect_t4(work)
    links = collect_links(work, t4)
    badlinks = bad_link_drills(work, t4)
    failures = failure_drills(work, t4)
    cards = review_cards(t4["notes"])

    head = run(["git", "rev-parse", "HEAD"], env=clean_env())
    version = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()

    payload = {
        "meta": {
            "label": DEMO_LABEL,
            "app_version": version,
            "base_commit": head["stdout"].strip(),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "python": sys.version.split()[0],
            "demo_cmd": t4["demo"]["cmd"],
            "demo_exit": t4["demo"]["exit"],
            "demo_log": t4["demo"]["log"],
            "vault_files": t4["vault_files"],
        },
        "sources": t4["sources"],
        "notes": t4["notes"],
        "index": t4["index"],
        "overview": t4["overview"],
        "audit": t4["audit"],
        "links": links,
        "badlinks": badlinks,
        "failures": failures,
        "cards": cards,
    }

    # 兜底：页面数据里不允许出现本机路径与占位密钥
    blob = json.dumps(payload, ensure_ascii=False)
    if DRILL_KEY in blob or str(work) in blob or str(BASE_DIR) in blob:
        raise SystemExit("页面数据里仍含本机路径或占位密钥，已中止生成")
    return payload


def render_html(payload: dict[str, Any]) -> str:
    """把数据塞进 docs/demo/page_template.html，产出单文件 index.html。"""
    template_path = DEMO_DIR / "page_template.html"
    template = template_path.read_text(encoding="utf-8")
    if template.count("__DEMO_DATA__") != 1:
        raise SystemExit("模板里的数据占位符必须且只能出现一次")
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    version = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
    return template.replace("__APP_VERSION__", version).replace("__DEMO_DATA__", data)


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 docs/demo/index.html")
    parser.add_argument("--work", type=Path, default=None, help="演练工作目录（默认临时目录）")
    parser.add_argument("--reuse-data", type=Path, default=None, help="复用已采集的数据 JSON，只重排页面")
    parser.add_argument("--data-out", type=Path, default=None, help="把采集到的数据另存一份 JSON")
    args = parser.parse_args()

    if args.reuse_data:
        payload = json.loads(args.reuse_data.read_text(encoding="utf-8"))
    else:
        work = args.work or Path(tempfile.mkdtemp(prefix="noteflow-demo-"))
        work.mkdir(parents=True, exist_ok=True)
        payload = build_payload(work)
        if args.data_out:
            args.data_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    html = render_html(payload)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"已生成 {OUT_HTML}（{len(html) / 1024:.0f} KB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
