"""A small Markdown renderer for the workshop site. Standard library only.

Supports what the course uses: headings, paragraphs, emphasis, inline code, links,
images, fenced code, tables, lists (nested, and task lists), block quotes, GitHub
alerts (> [!NOTE]), horizontal rules, and raw <details>/<summary> blocks.
"""

from __future__ import annotations

import html
import re
from typing import Callable

LinkFn = Callable[[str], str]


def slug(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def inline(text: str, link: LinkFn) -> str:
    codes: list[str] = []

    def keep_code(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = html.escape(text, quote=False)

    def make_link(m: re.Match) -> str:
        label, url = m.group(1), html.unescape(m.group(2))
        target = link(url)
        external = target.startswith("http")
        attrs = ' target="_blank" rel="noopener"' if external else ""
        return f'<a href="{html.escape(target)}"{attrs}>{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", make_link, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
ALERT = re.compile(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$")


class Renderer:
    def __init__(self, link: LinkFn, image: Callable[[str, str], str], checkbox: Callable[[str], str]):
        self.link = link
        self.image = image
        self.checkbox = checkbox

    def render(self, text: str) -> str:
        return "\n".join(self._blocks(text.splitlines()))

    def _blocks(self, lines: list[str]) -> list[str]:
        out: list[str] = []
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            if not stripped:
                i += 1
                continue
            if stripped.startswith("```"):
                lang = stripped[3:].strip()
                body = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    body.append(lines[i])
                    i += 1
                i += 1
                code = html.escape("\n".join(body))
                out.append(f'<div class="code"><button class="copy" type="button">Copy</button>'
                           f'<pre><code data-lang="{html.escape(lang)}">{code}</code></pre></div>')
                continue
            heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
            if heading:
                level = len(heading.group(1))
                content = inline(heading.group(2), self.link)
                out.append(f'<h{level} id="{slug(content)}">{content}</h{level}>')
                i += 1
                continue
            if stripped in ("---", "***"):
                out.append("<hr>")
                i += 1
                continue
            if stripped.startswith("<!-- widget:"):
                name = stripped[len("<!-- widget:"):].split("-->")[0].strip()
                out.append(f'<div class="widget" data-widget="{html.escape(name)}"></div>')
                i += 1
                continue
            if stripped.startswith("<details") or stripped.startswith("</details") or stripped.startswith("<summary"):
                out.append(stripped)
                i += 1
                continue
            image = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
            if image:
                out.append(self.image(image.group(2), image.group(1)))
                i += 1
                continue
            if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(lines[i].strip())
                    i += 1
                out.append(self._table(rows))
                continue
            if stripped.startswith(">"):
                quote = []
                while i < len(lines) and lines[i].strip().startswith(">"):
                    quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                    i += 1
                kind = ALERT.match(quote[0].strip()) if quote else None
                inner = "\n".join(self._blocks(quote[1:] if kind else quote))
                if kind:
                    out.append(f'<div class="callout {kind.group(1).lower()}">{inner}</div>')
                else:
                    out.append(f"<blockquote>{inner}</blockquote>")
                continue
            if LIST_ITEM.match(line) and len(LIST_ITEM.match(line).group(1)) == 0:
                ordered = LIST_ITEM.match(line).group(2)[0].isdigit()

                def same_kind(candidate: str) -> bool:
                    m = LIST_ITEM.match(candidate)
                    return bool(m) and not m.group(1) and m.group(2)[0].isdigit() == ordered

                block = []
                while i < len(lines):
                    current = lines[i]
                    if not current.strip():
                        nxt = lines[i + 1] if i + 1 < len(lines) else ""
                        if nxt.startswith("  ") or same_kind(nxt):
                            block.append(current)
                            i += 1
                            continue
                        break
                    if not current.startswith(" ") and not same_kind(current):
                        break
                    block.append(current)
                    i += 1
                out.append(self._list(block))
                continue
            para = []
            while i < len(lines) and lines[i].strip() and not self._starts_block(lines[i], lines, i):
                para.append(lines[i].strip())
                i += 1
            if not para:  # a line that looks like a block start but was not handled
                para.append(stripped)
                i += 1
            out.append(f"<p>{inline(' '.join(para), self.link)}</p>")
        return out

    def _starts_block(self, line: str, lines: list[str], i: int) -> bool:
        s = line.strip()
        return (s.startswith(("```", "#", ">", "<details", "</details", "<summary", "<!-- widget:"))
                or (s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]) is not None)
                or (LIST_ITEM.match(line) is not None and not line.startswith(" ")))

    def _table(self, rows: list[str]) -> str:
        def cells(row: str) -> list[str]:
            return [c.strip() for c in row.strip().strip("|").split("|")]

        head = cells(rows[0])
        body = [cells(r) for r in rows[2:]]
        thead = "".join(f"<th>{inline(c, self.link)}</th>" for c in head)
        tbody = "".join("<tr>" + "".join(f"<td>{inline(c, self.link)}</td>" for c in r) + "</tr>" for r in body)
        cls = "stack" if len(head) > 3 else ""
        return f'<div class="scroll"><table class="{cls}"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>'

    def _list(self, block: list[str]) -> str:
        ordered = bool(re.match(r"^\d+\.", block[0].strip()))
        items: list[list[str]] = []
        for line in block:
            m = LIST_ITEM.match(line)
            if m and not m.group(1):
                items.append([m.group(3)])
            elif items:
                items[-1].append(line[2:] if line.startswith("  ") else line)
        rendered = []
        is_task = False
        for item in items:
            first, rest = item[0], item[1:]
            task = re.match(r"^\[( |x)\]\s+(.*)$", first)
            if task:
                is_task = True
                body = self.checkbox(task.group(2)) 
            else:
                body = inline(first, self.link)
            if any(l.strip() for l in rest):
                nested = "\n".join(self._blocks([l[1:] if l.startswith(" ") and not l.startswith("  ") else l for l in rest]))
                body += nested
            rendered.append(f"<li>{body}</li>")
        tag = "ol" if ordered else "ul"
        cls = ' class="tasks"' if is_task else ""
        return f"<{tag}{cls}>" + "".join(rendered) + f"</{tag}>"
