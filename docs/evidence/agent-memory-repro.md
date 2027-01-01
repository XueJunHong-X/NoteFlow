# NoteFlow 分支验证记录 · 原页、增量和人工修改

[返回项目记忆](../agent-memory.md) · 2027-01-01 UTC · Windows、Python 3.12.10。测试使用独立临时目录、合成文件和模拟识别，未发送请求，未接触个人库。所有数值都来自本次固定版本的实验。

## 观察结果

**用例 A · NF-02**　页索引是红、蓝、绿三页，中间页只有 10 × 10 位图。四个版本都只返回红、绿，绿页从原第 3 页变成第 2 页。完成状态为 `done`，成功 2/2，下一次扫描调用单页处理 0 次。原索引有 3 页，完整性判断应保留缺页位置。该合成 ZIP 只模拟加载器使用的索引和引用，未测试真实矢量笔迹格式。

**用例 B · NF-03**　直接加载 2 页文字 PDF，每页均为“有文字、无图片路径”。原样放进合成包附件后，四个版本都返回 2 个“无文字、无图片路径”的页面。本例只测加载器返回值。

**用例 C · NF-04**　对同一路径依次做首次 10 页、原样再扫、重建 11 页且前 10 页内容不变、再扫 11 页。模型恒定返回按页区分的标题，本例未手改。统计模拟文本识别次数和正文笔记路径，不包括索引与导图。

| 版本 | 四轮识别次数 | 第三轮结果 | 第四轮累计待确认数 | 第四轮原 10 篇字节未变数 |
| --- | --- | --- | ---: | ---: |
| [主线 d2c1c22](https://github.com/XueJunHong-X/NoteFlow/commit/d2c1c2277397400f5058ff9a16b0cf730d26dd92) | 10、0、11、0 | 完成 11 页，前后共 11 个路径 | 0 | 0 |
| [拼接 0a9e145](https://github.com/XueJunHong-X/NoteFlow/commit/0a9e1457efa7f89cc97388def4b2468527f9a564) | 10、0、11、0 | 完成 11 页，前后共 11 个路径 | 0 | 0 |
| [远程 M1 a9b3d60](https://github.com/XueJunHong-X/NoteFlow/commit/a9b3d605c683da8455e96f05ad7f1bce9506e2db) | 10、0、11、0 | 完成 11 页，原 10 篇保留，前后共 21 个路径 | 0 | 10 |
| 本地 M1 快照，未提交 | 10、0、11、11 | 成功 1 页，另有 10 份待确认，前后共 11 个正文路径 | 20 | 10 |

**用例 D · NF-01**　新建另一个临时库，导入 2 页讲义。把第一页生成段落里的 `syllabus` 改为 `MANUAL_EDIT`，再用同路径导入 3 页版本。主线、拼接版均返回 `False False`，旧路径没有保住人工标记。远程 M1、本地 M1 均返回 `True True`，该文件字节和标记均保留。C 中仅凭字节变化不能断定丢了手改，D 才是人工修订的直接检验。

本地 M1 快照只用于历史比较，未随文档上传。此前针对该快照运行拼接、清单、M1 保护、命名四组既有测试，61 项通过。A–D 为额外实验，不能以 61 项通过推断以上问题已解决。模拟调用次数不能推算实际账单或 OCR 准确率。

## 如何复现

在可信的 NoteFlow 检出目录使用已安装项目依赖的 Python。先取得目标提交和记忆分支。下面的命令只读取 Git 对象，实验输出位于临时目录。PowerShell 示例使用 `HEAD`，可将其改为表中已获取的提交号。`WORKTREE` 选项仅用于有意核验当前未提交的代码。

```powershell
git fetch origin main m1/risk-fixes feat/goodnotes-compose docs/agent-memory
$doc = git show origin/docs/agent-memory:docs/evidence/agent-memory-repro.md
$code = [regex]::Match(($doc -join "`n"), '(?ms)^~~~python\r?\n(.*?)^~~~\s*$').Groups[1].Value
if (-not $code) { throw 'No reproduction script found' }
$code | python -B -X utf8 - HEAD
```

也可以将下方代码块单独保存到仓库外，再从仓库根目录执行 `python -B nf_check.py HEAD`（将脚本名替换为实际路径）。脚本用于记录现象。开发时应将相应行为写成目标分支上的正式断言，修复后依据[验收表](../agent-memory.md)复核。若实现改变导致接口调整，保留此处历史结果并另记新条件。

- A 先输出页序和颜色，再输出两轮的单页处理次数、状态、成功页数、清单总页数。
- B 每页输出两个布尔值，依次表示有无文字和图片路径。
- C 每行依次为本轮调用次数、状态、成功页数、累计待确认文件数、保留原字节的旧笔记数、首次与本轮清单中正文路径并集大小。
- D 先检查旧路径字节是否一致，再查人工标记是否仍在。

~~~python
import io, logging, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pymupdf
from PIL import Image

ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
logging.disable(logging.CRITICAL)
with tempfile.TemporaryDirectory(prefix="nf-check-") as tmp:
    root = Path(tmp)
    if ref == "WORKTREE":
        for f in [Path("main.py"), Path("config.py"), Path("VERSION"), *Path("src").rglob("*.py")]:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, root / f)
    else:
        rev = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                       ref + "^{commit}"], text=True).strip()
        print("commit", rev)
        data = subprocess.check_output(["git", "archive", "--format=zip", rev, "--",
                                        "main.py", "config.py", "VERSION", "src"])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(root, [f for f in z.namelist() if f.endswith(".py") or f == "VERSION"])
    for k in list(os.environ):
        if k.startswith("NOTEFLOW_"):
            del os.environ[k]
    for k in ("APPDATA", "LOCALAPPDATA", "NOTEFLOW_WORKSPACE"):
        (root / k).mkdir()
        os.environ[k] = str(root / k)
    sys.path.insert(0, str(root))
    import main
    from config import Settings
    from src import loader, manifest

    def setup(name):
        base = root / name
        s = Settings(watch_dir=base / "in", output_dir=base / "out",
                     vault_root=str(base / "vault"), api_key="fake",
                     api_base="https://example.invalid", model="test")
        s.ensure_dirs()
        return s

    def pdf(path, n):
        with pymupdf.open() as d:
            for i in range(1, n + 1):
                text = f"Lesson {i:02d} has selectable text and a long paragraph to test the syllabus."
                d.new_page().insert_text((40, 100), text)
            d.save(path)

    def predict(text, *args, **kwargs):
        return {"title": text[:9], "tags": [], "arrows": [],
                "sections": [{"level": 1, "heading": "Section", "content": text}]}

    def record(s, source):
        return manifest.read_manifest(s.output_dir, manifest.source_id_for(source))

    with patch("requests.sessions.Session.request", side_effect=AssertionError("offline only")) as net:
        s = setup("A")
        gn = s.watch_dir / "sample.goodnotes"
        ids = [str(UUID(int=i)).upper() for i in range(1, 7)]
        with zipfile.ZipFile(gn, "w") as z:
            z.writestr("index.notes.pb", " ".join("notes/" + i for i in ids[:3]))
            for i, color in enumerate(["red", "blue", "green"]):
                z.writestr("notes/" + ids[i], ids[i + 3])
                buf = io.BytesIO()
                Image.new("RGB", (10, 10) if i == 1 else (260, 210), color).save(buf, "PNG")
                z.writestr("attachments/" + ids[i + 3], buf.getvalue())
        for page in loader.load_pages(gn, root / "check"):
            with Image.open(page.image_path) as img:
                print("A", page.index, img.getpixel((0, 0)))
        with patch.object(main, "_process_page", return_value=(predict("Lecture"), None, "recognize", None)) as fn:
            for attempt in range(2):
                fn.reset_mock()
                main._run_once(s, False, False, 0)
                m = record(s, gn)
                print("A", fn.call_count, m["status"], m["pages_ok"], m["pages_total"])

        plain, wrapped = root / "plain.pdf", root / "wrapped.goodnotes"
        pdf(plain, 2)
        with zipfile.ZipFile(wrapped, "w") as z:
            z.writestr("attachments/" + ids[3], plain.read_bytes())
        for f in (plain, wrapped):
            print("B", f.name, [(bool(p.text), bool(p.image_path))
                                for p in loader.load_pages(f, root / "check")])

        s = setup("C")
        source = s.watch_dir / "test-lecture.pdf"
        with patch.object(main.recognizer, "recognize_text", side_effect=predict) as model:
            for step, n in enumerate([10, None, 11, None]):
                if n:
                    pdf(source, n)
                model.reset_mock()
                main._run_once(s, False, False, 0)
                m = record(s, source)
                if step == 0:
                    prior = {Path(p): Path(p).read_bytes() for p in m["notes"]}
                pending = sum(len(list((s.output_dir / name).glob("*.md")))
                              for name in ("pending", "pending-review"))
                kept = sum(p.is_file() and p.read_bytes() == data for p, data in prior.items())
                print("C", model.call_count, m["status"], m["pages_ok"], pending, kept,
                      len(set(m["notes"]) | {str(p) for p in prior}))
        s = setup("D")
        source = s.watch_dir / "test-lecture.pdf"
        with patch.object(main.recognizer, "recognize_text", side_effect=predict):
            pdf(source, 2)
            main._run_once(s, False, False, 0)
            path = Path(record(s, source)["notes"][0])
            original = path.read_text(encoding="utf-8")
            assert "syllabus" in original
            path.write_text(original.replace("syllabus", "MANUAL_EDIT"), encoding="utf-8")
            modified = path.read_bytes()
            pdf(source, 3)
            main._run_once(s, False, False, 0)
            print("D", path.is_file() and path.read_bytes() == modified,
                  path.is_file() and b"MANUAL_EDIT" in path.read_bytes())
        net.assert_not_called()
~~~
