#!/usr/bin/env python3
"""
md2html.py — 将含 LaTeX 公式的 Markdown 转为 MathJax 渲染的 HTML

用法:
    python scripts/md2html.py input.md              # 输出 input.html
    python scripts/md2html.py input.md -o out.html  # 指定输出路径
    python scripts/md2html.py input.md --mathjax-cdn https://cdn.jsdelivr.net/npm/mathjax@3
"""

from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path

# ── HTML 模板 ──────────────────────────────────────────────────────
HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<script>
MathJax = {{
  tex: {{
    inlineMath: [['\\\\(', '\\\\)']],
    displayMath: [['\\\\[', '\\\\]']],
    tags: 'ams'
  }},
  svg: {{ fontCache: 'global' }}
}};
window.addEventListener('load', function () {{
  if (window.MathJax && MathJax.typesetPromise) {{
    MathJax.typesetPromise();
  }}
}});
</script>
<script src="{mathjax_cdn}/es5/tex-svg.js" async></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script>
window.addEventListener('load', function () {{
  if (window.mermaid) {{
    mermaid.initialize({{ startOnLoad: true, theme: 'default' }});
    mermaid.run && mermaid.run();
  }}
}});
</script>
<style>
body {{
  margin: 0;
  font-family: "PingFang SC","Noto Sans SC","Microsoft YaHei",sans-serif;
  line-height: 1.8; color: #1a1a1a; background: #fff;
}}
.page {{
  display: flex;
  align-items: flex-start;
}}
.toc-sidebar {{
  position: sticky;
  top: 0;
  flex: 0 0 280px;
  width: 280px;
  height: 100vh;
  box-sizing: border-box;
  overflow-y: auto;
  padding: 24px 18px;
  border-right: 1px solid #d8e0ea;
  background: #f8fafc;
}}
.toc-title {{
  margin: 0 0 12px;
  font-size: 1.05em;
  font-weight: 700;
  color: #1a3a5c;
}}
.toc-link {{
  display: block;
  padding: 4px 6px;
  border-radius: 4px;
  color: #23445f;
  text-decoration: none;
  line-height: 1.45;
  font-size: 0.94em;
}}
.toc-link:hover {{
  background: #eaf2f9;
  color: #0f2f4a;
}}
.toc-level-1 {{ font-weight: 700; margin-top: 4px; }}
.toc-level-2 {{ padding-left: 16px; }}
.toc-level-3 {{ padding-left: 32px; font-size: 0.9em; }}
.content {{
  max-width: 900px;
  min-width: 0;
  margin: 0 auto;
  padding: 40px 36px;
}}
h1 {{ text-align:center; font-size:1.8em; border-bottom:2px solid #333; padding-bottom:.3em; }}
h2 {{ font-size:1.3em; margin-top:2em; color:#1a3a5c; border-left:4px solid #1a3a5c; padding-left:10px; }}
h3 {{ font-size:1.1em; margin-top:1.5em; color:#2c5f8a; }}
h1, h2, h3, h4, h5, h6 {{ scroll-margin-top: 18px; }}
p {{ margin:.8em 0; }}
ul, ol {{ padding-left:2em; }}
li {{ margin:.4em 0; }}
a {{ color:#1d4f7a; }}
img {{ max-width:100%; height:auto; display:block; margin:18px auto; border:1px solid #e5e7eb; border-radius:4px; }}
table {{ border-collapse:collapse; width:100%; margin:1em 0; font-size:0.95em; }}
th, td {{ border:1px solid #d0d7de; padding:8px 10px; text-align:left; }}
th {{ background:#f3f6fa; color:#1a3a5c; font-weight:600; }}
tr:nth-child(even) td {{ background:#fafbfc; }}
mjx-container[jax="SVG"] {{ overflow-x:auto; overflow-y:hidden; }}
code {{ background:#f4f4f4; padding:2px 5px; border-radius:3px; font-size:0.9em; }}
pre {{ background:#f4f4f4; padding:12px; border-radius:5px; overflow-x:auto; }}
pre code {{ background:none; padding:0; }}
.math-block {{
  margin: 1em 0;
  overflow-x: auto;
  overflow-y: hidden;
}}
.mermaid {{
  margin: 1em 0;
  overflow-x: auto;
  overflow-y: hidden;
}}
@media print {{
  .page {{ display:block; }}
  .toc-sidebar {{ display:none; }}
  .content {{ max-width:100%; padding:20px; }}
  mjx-container {{ font-size:100% !important; }}
}}
@media (max-width: 1100px) {{
  .page {{ display:block; }}
  .toc-sidebar {{
    position: relative;
    width: auto;
    height: auto;
    max-height: 45vh;
    border-right: 0;
    border-bottom: 1px solid #d8e0ea;
  }}
  .content {{ padding: 28px 20px; }}
}}
</style>
</head>
<body>
<div class="page">
{toc}
<main class="content">
{body}
</main>
</div>
</body>
</html>
"""


def _escape_html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def convert_md_to_body(
    md_text: str,
    md_path: Path | None = None,
    output_path: Path | None = None,
    heading_ids: dict[int, str] | None = None,
) -> str:
    """
    将 Markdown 文本转为 HTML body 内容。
    - 保留 \\[...\\] 和 \\(...\\) 原样不动（MathJax 会处理）
    - 处理标题、列表、段落、代码块、行内代码、粗体、斜体
    """
    lines = md_text.split("\n")
    html_parts: list[str] = []
    i = 0
    if _has_leading_toc(lines):
        while i < len(lines) and not re.match(r"^#\s+", lines[i]):
            i += 1

    while i < len(lines):
        line = lines[i]

        if not line.strip():
            i += 1
            continue

        if line.strip().startswith("\\["):
            buf = [line]
            if not line.strip().endswith("\\]") or line.strip() == "\\[":
                i += 1
                while i < len(lines):
                    buf.append(lines[i])
                    if lines[i].strip().endswith("\\]"):
                        break
                    i += 1
            html_parts.append("\n".join(buf) + "\n")
            i += 1
            continue

        if line.strip().startswith("```"):
            lang = line.strip().lstrip("`").strip().lower()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(_escape_html(lines[i]))
                i += 1
            i += 1
            code = "\n".join(buf)
            if lang == "mermaid":
                html_parts.append('<div class="mermaid">\n' + "\n".join(buf) + "\n</div>")
                continue
            if lang in {"math", "latex", "tex"}:
                html_parts.append("<div class=\"math-block\">\\[\n" + "\n".join(buf) + "\n\\]</div>")
                continue
            if lang:
                html_parts.append(f'<pre><code class="language-{_escape_html(lang)}">{code}</code></pre>')
            else:
                html_parts.append(f"<pre><code>{code}</code></pre>")
            continue

        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            text = _inline_md(m.group(2))
            heading_id = heading_ids.get(i, "") if heading_ids else ""
            id_attr = f' id="{_escape_html(heading_id)}"' if heading_id else ""
            html_parts.append(f"<h{level}{id_attr}>{text}</h{level}>")
            i += 1
            continue

        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line.strip())
        if m:
            alt = _escape_html(m.group(1))
            src = _escape_html(_resolve_asset_src(m.group(2), md_path, output_path))
            html_parts.append(f'<img src="{src}" alt="{alt}">')
            i += 1
            continue

        if _is_table_start(lines, i):
            header = _split_table_row(lines[i])
            align = _split_table_row(lines[i + 1])
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_table_row(lines[i]))
                i += 1
            html_parts.append(_table_to_html(header, align, rows))
            continue

        m = re.match(r"^\s*(\d+)\.\s+(.*)", line)
        if m:
            items = []
            while i < len(lines):
                m2 = re.match(r"^\s*(\d+)\.\s+(.*)", lines[i])
                if m2:
                    items.append(f"<li>{_inline_md(m2.group(2))}</li>")
                    i += 1
                else:
                    break
            html_parts.append("<ol>\n" + "\n".join(items) + "\n</ol>")
            continue

        if re.match(r"^\s*[-*]\s+", line):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                text = re.sub(r"^\s*[-*]\s+", "", lines[i])
                items.append(f"<li>{_inline_md(text)}</li>")
                i += 1
            html_parts.append("<ul>\n" + "\n".join(items) + "\n</ul>")
            continue

        buf = []
        while i < len(lines) and lines[i].strip() and not _is_block_start(lines[i]):
            buf.append(lines[i])
            i += 1
        if buf:
            html_parts.append(f"<p>{_inline_md(' '.join(buf))}</p>")
        else:
            html_parts.append(f"<p>{_inline_md(line.strip())}</p>")
            i += 1

    return "\n\n".join(html_parts)


def _resolve_asset_src(src: str, md_path: Path | None, output_path: Path | None) -> str:
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", src) or src.startswith("/"):
        return src
    if md_path is None or output_path is None:
        return src
    abs_src = (md_path.parent / src).resolve()
    out_dir = output_path.parent.resolve()
    try:
        return abs_src.relative_to(out_dir).as_posix()
    except ValueError:
        import os

        return os.path.relpath(abs_src, out_dir).replace(os.sep, "/")


def _split_table_row(line: str) -> list[str]:
    row = line.strip().strip("|")
    return [cell.strip() for cell in row.split("|")]


def _is_table_start(lines: list[str], i: int) -> bool:
    if i + 1 >= len(lines):
        return False
    if not lines[i].strip().startswith("|") or not lines[i + 1].strip().startswith("|"):
        return False
    cells = _split_table_row(lines[i + 1])
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c) for c in cells)


def _table_to_html(header: list[str], align: list[str], rows: list[list[str]]) -> str:
    def align_attr(idx: int) -> str:
        if idx >= len(align):
            return ""
        val = align[idx]
        if val.startswith(":") and val.endswith(":"):
            return ' style="text-align:center"'
        if val.endswith(":"):
            return ' style="text-align:right"'
        return ""

    th = "".join(f"<th{align_attr(i)}>{_inline_md(_escape_html(cell))}</th>" for i, cell in enumerate(header))
    body_rows = []
    for row in rows:
        padded = row + [""] * max(0, len(header) - len(row))
        tds = "".join(f"<td{align_attr(i)}>{_inline_md(_escape_html(cell))}</td>" for i, cell in enumerate(padded[: len(header)]))
        body_rows.append(f"<tr>{tds}</tr>")
    return "<table>\n<thead><tr>" + th + "</tr></thead>\n<tbody>\n" + "\n".join(body_rows) + "\n</tbody>\n</table>"


def _is_block_start(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s.startswith("\\["):
        return True
    if s.startswith("#"):
        return True
    if s.startswith("```"):
        return True
    if re.match(r"^[-*]\s+", s):
        return True
    if re.match(r"^\d+\.\s+", s):
        return True
    return False


def _has_leading_toc(lines: list[str]) -> bool:
    """判断文档开头是否是手写目录列表，HTML 中改用自动侧边栏目录。"""
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    toc_lines = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue
        if re.match(r"^\s*[-*]\s+\[[^\]]+\]\(#[^)]+\)\s*$", line):
            toc_lines += 1
            idx += 1
            continue
        break
    return toc_lines >= 2


def _strip_inline_markup(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!!)\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text.strip()


def _slugify_heading(text: str) -> str:
    text = _strip_inline_markup(text).lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_]+", "-", text, flags=re.UNICODE).strip("-")
    return text or "section"


def _collect_headings(md_text: str) -> tuple[list[dict[str, object]], dict[int, str]]:
    lines = md_text.split("\n")
    headings: list[dict[str, object]] = []
    heading_ids: dict[int, str] = {}
    used: dict[str, int] = {}
    in_fence = False

    for idx, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if not m:
            continue
        level = len(m.group(1))
        text = _strip_inline_markup(m.group(2))
        base = _slugify_heading(text)
        count = used.get(base, 0)
        used[base] = count + 1
        heading_id = base if count == 0 else f"{base}-{count + 1}"
        heading_ids[idx] = heading_id
        headings.append({"level": level, "text": text, "id": heading_id})
    return headings, heading_ids


def _build_toc_html(headings: list[dict[str, object]]) -> str:
    items = []
    for heading in headings:
        level = int(heading["level"])
        if level > 3:
            continue
        text = _escape_html(str(heading["text"]))
        heading_id = _escape_html(str(heading["id"]))
        items.append(f'<a class="toc-link toc-level-{level}" href="#{heading_id}">{text}</a>')
    if not items:
        return ""
    return '<nav class="toc-sidebar">\n<div class="toc-title">目录</div>\n' + "\n".join(items) + "\n</nav>"


def _escape_attr(text: str) -> str:
    return _escape_html(text).replace('"', "&quot;")


def _inline_md(text: str) -> str:
    """处理行内 Markdown：行内代码、粗体、斜体（不碰 LaTeX 分隔符）。"""
    text = re.sub(
        r"(?<!!)\[([^\]]+)\]\(([^)]+)\)",
        lambda m: f'<a href="{_escape_attr(m.group(2))}">{m.group(1)}</a>',
        text,
    )
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)
    return text


def md_to_html(md_path: str, output: str | None = None, mathjax_cdn: str | None = None) -> str:
    """读取 Markdown 文件，返回完整 HTML 字符串。"""
    md_file = Path(md_path)
    md_text = md_file.read_text(encoding="utf-8")
    m = re.search(r"^#\s+(.+)", md_text, re.MULTILINE)
    title = m.group(1).strip() if m else md_file.stem
    out_file = Path(output) if output else None
    headings, heading_ids = _collect_headings(md_text)
    body = convert_md_to_body(md_text, md_file, out_file, heading_ids=heading_ids)
    toc = _build_toc_html(headings)
    cdn = mathjax_cdn or "https://cdn.jsdelivr.net/npm/mathjax@3"
    return HTML_TEMPLATE.format(title=_escape_html(title), mathjax_cdn=cdn, toc=toc, body=body)


def main():
    parser = argparse.ArgumentParser(
        description="将含 LaTeX 公式的 Markdown 转为 MathJax 渲染的 HTML"
    )
    parser.add_argument("input", help="输入 Markdown 文件路径")
    parser.add_argument("-o", "--output", help="输出 HTML 路径（默认同名 .html）")
    parser.add_argument("--mathjax-cdn", help="MathJax CDN 地址（默认 jsdelivr）")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误: 文件不存在 {input_path}", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output) if args.output else input_path.with_suffix(".html")
    html = md_to_html(str(input_path), output=str(output_path), mathjax_cdn=args.mathjax_cdn)
    output_path.write_text(html, encoding="utf-8")
    print(f"✅ 已生成: {output_path}")


if __name__ == "__main__":
    main()
