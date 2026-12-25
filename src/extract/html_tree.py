"""HTML held as text inside an XML element, read into elements a dialect's rules can name.

Sweden's Riksdag publishes each document as XML whose `<html>` element holds the text as
escaped HTML (`&lt;p class="p0 ft0"&gt;…`), in whatever form the document reached it: a
PDF converted to positioned paragraphs, a Word export, or lines broken by `<br>`. A
dialect names such elements in `document.embedded_html`; the extractor replaces the
element's text with the elements this module builds, so every other rule reads them as if
the publisher had nested them.

The builder is lenient, as browsers are: void elements (`br`, `img`) hold nothing, an end
tag closes up to the element it names and is ignored when none is open, and a block that
opens inside a paragraph closes the paragraph first. `head`, `style`, `script` and
`title` are dropped with their content; `html` and `body` are unwrapped. Tags are lower
case. Python's own `html.parser`: no dependency, and the text is not XML.
"""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from html.parser import HTMLParser

__all__ = ["graft_html", "parse_html"]

_DOUBLED = re.compile(r'=""([^"<>]*)""')

_TAG = re.compile(r"<[A-Za-z!/][^>]*>")

VOID = frozenset(
    [
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
        "ingenbild",
    ]
)
DROPPED = frozenset({"head", "style", "script", "title"})
UNWRAPPED = frozenset({"html", "body"})
#: A paragraph closes when one of these opens inside it.
CLOSES_P = frozenset(
    [
        "address",
        "article",
        "aside",
        "blockquote",
        "div",
        "dl",
        "fieldset",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "menu",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "ul",
    ]
)
#: An open element of this tag closes when another of the same opens beside it.
SELF_CLOSING: dict[str, frozenset[str]] = {
    "li": frozenset({"li"}),
    "dt": frozenset({"dt", "dd"}),
    "dd": frozenset({"dt", "dd"}),
    "tr": frozenset({"tr"}),
    "td": frozenset({"td", "th", "tr"}),
    "th": frozenset({"td", "th", "tr"}),
    "option": frozenset({"option"}),
}


def _attrs(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
    return {k.lower(): v or "" for k, v in attrs}


class _Builder(HTMLParser):
    def __init__(self, root: ET.Element) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[ET.Element] = [root]
        self.dropping = 0

    def _append_text(self, text: str) -> None:
        parent = self.stack[-1]
        if len(parent):
            last = parent[-1]
            last.tail = (last.tail or "") + text
        else:
            parent.text = (parent.text or "") + text

    def _close(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in DROPPED:
            self.dropping += 1
            return
        if self.dropping or tag in UNWRAPPED:
            return
        if tag in CLOSES_P and any(e.tag == "p" for e in self.stack[1:]):
            self._close("p")
        # `<td>` after `<td>`, `<tr>` after a cell: close what the new one ends.
        while len(self.stack) > 1 and tag in SELF_CLOSING.get(self.stack[-1].tag, ()):
            self.stack.pop()
        element = ET.SubElement(self.stack[-1], tag, _attrs(attrs))
        if tag not in VOID:
            self.stack.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in DROPPED or self.dropping or tag in UNWRAPPED:
            return
        ET.SubElement(self.stack[-1], tag, _attrs(attrs))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in DROPPED:
            self.dropping = max(0, self.dropping - 1)
            return
        if self.dropping or tag in UNWRAPPED or tag in VOID:
            return
        self._close(tag)

    def handle_data(self, data: str) -> None:
        if not self.dropping:
            self._append_text(data)


#: Blocks whose loose text a run of `<br>`s divides into paragraphs.
BREAKABLE = frozenset({"div", "td", "th", "li", "dd", "blockquote", "center"})


#: A blank line: two line ends with nothing but spaces between them.
_BLANK = re.compile(r"\n[ \t]*\n")


def _paragraphs(element: ET.Element, preformatted: frozenset[str] = frozenset()) -> None:
    """Split the loose text of `element` into `<p>`s at every run of two or more `<br>`.

    A document typed as lines (`Regeringens proposition<br> 1997/98:71<br> <br> Förstärkt
    tillsyn …`) marks a paragraph by a blank line, as a browser shows it; read as one
    block, a 400-page bill would be one paragraph that no chunk boundary can fall inside.
    In a `preformatted` element a blank line in the text itself is that break too.
    """
    for child in list(element):
        _paragraphs(child, preformatted)
    pre = element.tag in preformatted and bool(
        _BLANK.search("".join([element.text or "", *(c.tail or "" for c in element)]))
    )
    breaks = sum(1 for c in element if c.tag == "br")
    if not pre and (element.tag not in BREAKABLE or breaks < 2):
        return
    texts: list[ET.Element | str] = [element.text or ""]
    for child in list(element):
        texts.extend([child, child.tail or ""])
        child.tail = None
    nodes: list[ET.Element | str] = []
    for node in texts:
        if isinstance(node, str) and pre:
            # A blank line is a run of two breaks: the loop below divides there.
            for n, part in enumerate(_BLANK.split(node)):
                if n:
                    nodes.extend([ET.Element("br"), ET.Element("br")])
                nodes.append(part)
        else:
            nodes.append(node)
    groups: list[list[ET.Element | str]] = [[]]
    i = 0
    while i < len(nodes):
        node = nodes[i]
        if isinstance(node, ET.Element) and node.tag == "br":
            j = i + 1
            run = 1
            while j < len(nodes):
                nxt = nodes[j]
                if isinstance(nxt, str) and not nxt.strip():
                    j += 1
                elif isinstance(nxt, ET.Element) and nxt.tag == "br":
                    run += 1
                    j += 1
                else:
                    break
            if run >= 2:
                groups.append([])
                i = j
                continue
        groups[-1].append(node)
        i += 1
    if len(groups) < 2:  # no blank line: leave it as the publisher printed it
        _restore(element, nodes)
        return
    for child in list(element):
        element.remove(child)
    element.text = None
    for group in groups:
        if not any((n.strip() if isinstance(n, str) else True) for n in group):
            continue
        para = ET.SubElement(element, "p")
        _restore(para, group)


def _restore(parent: ET.Element, nodes: list[ET.Element | str]) -> None:
    """Put `nodes` (text and elements, in order) back as `parent`'s content."""
    for child in list(parent):
        parent.remove(child)
    parent.text = None
    last: ET.Element | None = None
    for node in nodes:
        if isinstance(node, str):
            if last is None:
                parent.text = (parent.text or "") + node
            else:
                last.tail = (last.tail or "") + node
        else:
            parent.append(node)
            last = node


def parse_html(
    text: str,
    tag: str = "html",
    *,
    preformatted: frozenset[str] = frozenset(),
    blank_lines: bool = True,
) -> ET.Element:
    """`text` read as HTML, under a new element named `tag`; loose text divided into
    paragraphs at blank lines (`_paragraphs`, unless `blank_lines` is false), and the text
    of a `preformatted` element at its own."""
    root = ET.Element(tag)
    if not _TAG.search(text):
        # ! Plain text, ✗ HTML: the Riksdag files some documents as text with no tag at all
        # (`text/tml`, a 2002 skrivelse of 121,528 characters). A browser would run it into
        # one paragraph; its blank lines are its paragraphs.
        for para in re.split(r"\n\s*\n", html.unescape(text)):
            if para.strip():
                ET.SubElement(root, "p").text = para.strip()
        return root
    builder = _Builder(root)
    builder.feed(text)
    builder.close()
    if blank_lines:
        _paragraphs(root, preformatted)
    return root


def graft_html(
    element: ET.Element,
    *,
    preformatted: frozenset[str] = frozenset(),
    blank_lines: bool = True,
    doubled_quotes: bool = False,
    marked_lines: Mapping[str, str] | None = None,
) -> None:
    """Replace `element`'s text with the elements its text is, as HTML, inside one `<div>`.

    The `<div>` holds text the HTML prints outside any element (`Socialutskottets yttrande
    <br><br>2001/02:SoU1y …`), which a dialect reads only inside a container. Its attributes
    and tail stay; any children it had are replaced. `doubled_quotes` reads `class=""x""`
    as `class="x"`; `marked_lines` (pattern -> tag) wraps each match in that element."""
    text = "".join(element.itertext())
    if doubled_quotes:
        text = _DOUBLED.sub(r'="\1"', text)
    for pattern, tag in (marked_lines or {}).items():
        text = re.sub(pattern, rf"<{tag}>\g<0></{tag}>", text)
    parsed = parse_html(
        text,
        "div",
        preformatted=preformatted,
        blank_lines=blank_lines,
    )
    for child in list(element):
        element.remove(child)
    element.text = None
    element.append(parsed)
