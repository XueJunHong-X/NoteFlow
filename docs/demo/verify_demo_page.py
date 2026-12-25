"""验证 docs/demo/index.html：静态检查 + headless 浏览器逐点交互。

验证内容：
1. 静态：单文件、无外链、无 API Key、固定标注、6 步与坏链/失败态入口齐全。
2. 浏览器：断网 + file:// 打开，控制台 0 报错，逐一点击 6 步、5 个坏链预设、
   1 个自定义端点、4 个失败态卡片，并记录判定耗时。

用法：
    python docs/demo/verify_demo_page.py                     # 打印报告
    python docs/demo/verify_demo_page.py --json report.json  # 另存 JSON
    CHROMIUM_PATH=/usr/bin/chromium python docs/demo/verify_demo_page.py

依赖：playwright（pip install playwright）+ 本机 Chromium/Chrome。
页面本身不需要 Python；本脚本只是复核工具。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]
PAGE = BASE_DIR / "docs" / "demo" / "index.html"

LABEL = "演示数据，来自本地离线运行"


def static_checks(html: str) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("固定标注常驻", LABEL in html, f"页面包含「{LABEL}」")

    # 只看静态标记：内联脚本里的模板字符串由浏览器运行期生成，交给请求日志复核
    static_markup = re.sub(r"<script[\s\S]*?</script>", "", html)
    static_markup = re.sub(r"<style[\s\S]*?</style>", "", static_markup)
    external_attrs = re.findall(r'(?:src|href)\s*=\s*"([^"]+)"', static_markup)
    bad_attrs = [value for value in external_attrs if not (value.startswith("data:") or value.startswith("#"))]
    add("无外链资源属性", not bad_attrs, f"静态 src/href 共 {len(external_attrs)} 处，非 data:/锚点的有 {len(bad_attrs)} 处")

    add("无外链脚本/样式", "<script src" not in html and "@import" not in html, "没有 <script src> 与 @import")
    add("无网络调用代码", "fetch(" not in html and "XMLHttpRequest" not in html and "WebSocket" not in html, "页面 JS 不含 fetch/XHR/WebSocket")

    urls = sorted(set(re.findall(r"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+", html)))
    add(
        "URL 只出现在说明文字里",
        all("127.0.0.1" in url for url in urls),
        f"文本中的 URL：{urls or '无'}（仅本地演练地址，不是页面请求）",
    )

    key_like = re.findall(r"sk-[A-Za-z0-9]{8,}|Bearer\s+[A-Za-z0-9._-]{8,}", html)
    add("无 API Key", not key_like, f"疑似密钥片段 {len(key_like)} 处")

    step_names = ["导入示例", "处理中", "结构化 Markdown", "课程索引", "双链", "复习卡"]
    add("6 步导航存在", all(name in html for name in step_names), "页面内联脚本定义了 6 个步骤")
    return checks


def browser_checks(page_path: Path) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    executable = os.environ.get("CHROMIUM_PATH")
    if not executable:
        for candidate in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
            if Path(candidate).exists():
                executable = candidate
                break

    console: list[dict[str, str]] = []
    page_errors: list[str] = []
    requests: list[str] = []
    results: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "ok": bool(ok), "detail": detail})

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = browser.new_context(offline=True, viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on("console", lambda msg: console.append({"type": msg.type, "text": msg.text}))
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on("request", lambda req: requests.append(req.url))

        url = page_path.resolve().as_uri()
        page.goto(url, wait_until="load")

        add("file:// 断网可打开", page.title().startswith("NoteFlow"), f"title={page.title()}")
        add("固定标注可见", page.locator("#demo-label").inner_text().strip() == LABEL, page.locator("#demo-label").inner_text())

        # ---- 6 步 ---------------------------------------------------------
        step_marks = {
            1: "导入示例",
            2: "处理中",
            3: "结构化 Markdown",
            4: "课程索引",
            5: "双链",
            6: "复习卡",
        }
        for step in range(1, 7):
            page.click(f'[data-action="step"][data-step="{step}"]')
            heading = page.locator("#panel h2").first.inner_text()
            ok = step_marks[step] in heading
            add(f"第 {step} 步可点并渲染", ok, heading)

            if step == 1:
                page.click('[data-action="import"]')
                text = page.locator("#panel").inner_text()
                add("第 1 步导入后状态更新", "已放入监听目录" in text, "出现「已放入监听目录」")
            elif step == 2:
                page.wait_for_selector('[data-proc="done"]', timeout=15000)
                log_text = page.locator("#proc-log").inner_text()
                add(
                    "第 2 步真实日志渲染",
                    "识别" in log_text and "渲染归档" in log_text and "清单" in log_text,
                    f"日志 {len(log_text.splitlines())} 行",
                )
            elif step == 3:
                text = page.locator("#panel").inner_text()
                add(
                    "第 3 步结构化内容",
                    "Biology - Photosynthesis" in text and "Light reaction" in text and "思维导图" in text,
                    "含标题层级、章节与思维导图",
                )
                page.click('[data-action="view"][data-view="source"]')
                add("第 3 步可切源码", "---" in page.locator("#panel pre").first.inner_text(), "Markdown 原文可见")
                page.click('[data-action="view"][data-view="render"]')
                page.click('[data-action="note"][data-index="1"]')
                add("第 3 步可切笔记", "Calculus - Limits" in page.locator("#panel").inner_text(), "切到第 2 篇")
            elif step == 4:
                text = page.locator("#panel").inner_text()
                add(
                    "第 4 步索引与总览",
                    "共 2 篇笔记" in text and "课程总览" in text,
                    "索引与总览内容来自真实产物",
                )
            elif step == 5:
                text = page.locator("#panel").inner_text()
                add(
                    "第 5 步链接审计",
                    "悬空链接 0 条" in text and "冷启动阈值" in text,
                    "审计结果与冷启动原因可见",
                )
            elif step == 6:
                cards = page.locator(".flash")
                add("第 6 步复习卡数量", cards.count() == 6, f"{cards.count()} 张")
                page.locator(".flash").first.click()
                add("第 6 步可翻转", "讲了什么" in page.locator(".flash").first.inner_text(), "卡片翻转后显示答案")

        # ---- 坏链拒绝 -----------------------------------------------------
        probes = page.evaluate(
            "() => JSON.parse(document.getElementById('demo-data').textContent).badlinks.probes"
        )
        for probe in probes:
            page.evaluate("() => { document.getElementById('bad-verdict').innerHTML = ''; }")
            started = time.time()
            page.click(f'[data-action="bad-preset"][data-id="{probe["id"]}"]')
            page.wait_for_selector("#bad-verdict .verdict", timeout=1000)
            elapsed_ms = round((time.time() - started) * 1000, 1)
            verdict = page.locator("#bad-verdict .verdict")
            got = verdict.get_attribute("data-verdict")
            rule = verdict.get_attribute("data-rule")
            expected = "accept" if probe["expect"] == "accept" else "reject"
            ok = got == expected and elapsed_ms < 1000
            add(
                f"坏链预设「{probe['kind']}」",
                ok,
                f"判定={got}（期望 {expected}）· 规则 {rule} · 点击到出结果 {elapsed_ms} ms",
            )
            if expected == "reject":
                text = verdict.inner_text()
                add(
                    f"坏链「{probe['kind']}」说明原因且不造死链",
                    "原因：" in text and "没有新增任何死链" in text,
                    "含中文原因与「vault 里没有新增任何死链」",
                )

        page.evaluate("() => { document.getElementById('bad-verdict').innerHTML = ''; }")
        page.fill("#bad-input", "Photosynthesis")
        started = time.time()
        page.click('[data-action="bad-check"]')
        page.wait_for_selector("#bad-verdict .verdict", timeout=1000)
        elapsed_ms = round((time.time() - started) * 1000, 1)
        verdict = page.locator("#bad-verdict .verdict")
        add(
            "自定义端点校验",
            verdict.get_attribute("data-verdict") == "reject" and elapsed_ms < 1000,
            f"判定={verdict.get_attribute('data-verdict')} · {elapsed_ms} ms",
        )

        # ---- 失败态 -------------------------------------------------------
        cards = page.locator(".fail")
        add("失败态卡片数量", cards.count() == 4, f"{cards.count()} 张")
        for failure_id, title in (("nokey", "无 Key"), ("offline", "断网"), ("blurry", "扫描件模糊"), ("huge", "超大文件")):
            card = page.locator(f'[data-failure="{failure_id}"]')
            text = card.inner_text()
            ok = title in text and "中文原因" in text and "下一步（出口）" in text and "不丢已完成页" in text
            add(f"失败态「{title}」", ok, "含中文原因、出口与不丢已完成页")

        # ---- 汇总 ---------------------------------------------------------
        add("控制台 0 报错", not [item for item in console if item["type"] in ("error", "warning")], f"控制台消息 {len(console)} 条")
        add("无未捕获异常", not page_errors, f"pageerror {len(page_errors)} 条")
        non_file = [url for url in requests if not url.startswith("file://")]
        add("无任何网络请求", not non_file, f"请求 {len(requests)} 个，非 file:// 的 {len(non_file)} 个")

        browser.close()

    return {
        "console": console,
        "page_errors": page_errors,
        "requests": requests,
        "checks": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="验证 docs/demo/index.html")
    parser.add_argument("--page", type=Path, default=PAGE)
    parser.add_argument("--json", type=Path, default=None, help="把报告另存为 JSON")
    parser.add_argument("--skip-browser", action="store_true", help="只做静态检查")
    args = parser.parse_args()

    html = args.page.read_text(encoding="utf-8")
    report: dict[str, Any] = {
        "page": str(args.page),
        "bytes": len(html.encode("utf-8")),
        "static": static_checks(html),
    }

    if not args.skip_browser:
        report["browser"] = browser_checks(args.page)

    failed = [item for item in report["static"] if not item["ok"]]
    if "browser" in report:
        failed += [item for item in report["browser"]["checks"] if not item["ok"]]

    items = list(report["static"]) + list(report.get("browser", {}).get("checks", []))
    for item in items:
        mark = "PASS" if item["ok"] else "FAIL"
        print(f"[{mark}] {item['name']} —— {item['detail']}")

    if args.json:
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n合计 {len(items)} 项，失败 {len(failed)} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
