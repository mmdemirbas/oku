"""What a diagram's `steps` may name, read from its Mermaid source.

`steps` on an `oku-diagram` walks a reader along a route: each step names
boxes in order (`["M", "S"]`), and the arrows between them light with them.
The kit resolves those names in the browser, against the drawing. `oku
check` has no browser, so this module reads the same names from the source.

It is a reader, not a validator. A statement it does not understand makes
the reading incomplete (`Graph.complete`), and an incomplete one accuses no
arrow, and a box only when its name is nowhere in the source: a warning on
a page that draws well teaches authors to ignore the check.
`browser/test_diagram_steps.py` holds it against Mermaid's own parser.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

# How a diagram type is said to an author, by the word its source opens
# with. The first group is what a step can walk; the kit's own list is
# `OKU_STEP_KINDS` in chrome.js, held against this one by
# test_authority_agreement.py.
STEP_KINDS = {
    "flowchart": "flowchart",
    "flowchart-elk": "flowchart",
    "graph": "flowchart",
    "stateDiagram": "state",
    "stateDiagram-v2": "state",
    "classDiagram": "class",
    "classDiagram-v2": "class",
    "erDiagram": "er",
    "requirementDiagram": "requirement",
    "sequenceDiagram": "sequence",
    "architecture-beta": "architecture",
    "architecture": "architecture",
    "block-beta": "block",
    "block": "block",
    "C4Context": "c4",
    "C4Container": "c4",
    "C4Component": "c4",
    "C4Dynamic": "c4",
    "C4Deployment": "c4",
    "gitGraph": "git",
}
_KIND_WORDS = {
    "flowchart": "flowchart",
    "state": "state diagram",
    "class": "class diagram",
    "er": "ER diagram",
    "requirement": "requirement diagram",
    "sequence": "sequence diagram",
    "architecture": "architecture diagram",
    "block": "block diagram",
    "c4": "C4 diagram",
    "git": "git graph",
}


@dataclass
class Edge:
    start: str
    end: str
    id: str = ""
    label: str = ""


@dataclass
class Graph:
    """The names a path can use. A sequence diagram has messages instead."""

    kind: str
    nodes: list[str] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    messages: int = 0
    complete: bool = True

    def add(self, name: str) -> str:
        if name and name not in self.nodes:
            self.nodes.append(name)
        return name


_FRONT_RE = re.compile(r"^\s*---[ \t]*\r?\n[\s\S]*?\n[ \t]*---[ \t]*(?=\r?\n|$)")
_DIRECTIVE_RE = re.compile(r"%%\{[\s\S]*?\}%%")


def _body(src: str) -> tuple[str, str]:
    """The source's opening word, and what follows it, comments gone."""
    text = _DIRECTIVE_RE.sub("", _FRONT_RE.sub("", src))
    text = "\n".join("" if ln.lstrip().startswith("%%") else ln for ln in text.splitlines())
    m = re.match(r"\s*([\w-]+)", text)
    return (m.group(1), text[m.end() :]) if m else ("", "")


def read(src: str) -> Graph | None:
    """The diagram's names, or None for a type a step cannot walk."""
    word, body = _body(src)
    kind = STEP_KINDS.get(word)
    if kind is None:
        return None
    return _READERS[kind](body)


# ---------------------------------------------------------------- flowchart

_LINK_RE = re.compile(
    r"""\s*(?:
      [xo<]?--+[-xo>]
    | [xo<]?==+[=xo>]
    | [xo<]?-?\.+-[xo>]?
    | ~~~+
    )""",
    re.X,
)
# A link opened with its words inside it: `-- yes -->`, `== yes ==>`, `-. yes .->`.
_LINK_OPEN = (
    (re.compile(r"\s*[xo<]?--\s*"), re.compile(r"\s*[xo<]?--+[-xo>]")),
    (re.compile(r"\s*[xo<]?==\s*"), re.compile(r"\s*[xo<]?==+[=xo>]")),
    (re.compile(r"\s*[xo<]?-\.\s*"), re.compile(r"\s*[xo<]?\.+-[xo>]?")),
)
_FLOW_ID_RE = re.compile(r"(?:[^\s\[\](){}<>|&;:@,\"=~-]|=(?!=)|-(?![-.>=]))+")
_FLOW_SKIP_RE = re.compile(
    r"(?:classDef|class|style|linkStyle|click|direction|accTitle|accDescr|href|call)\b[^\n;]*"
)
_PAIRS = {"[": "]", "(": ")", "{": "}"}


def _quoted(text: str, at: int) -> int:
    end = text.find('"', at + 1)
    return len(text) if end < 0 else end + 1


def _shape(text: str, at: int) -> int:
    """Past a node's shape: brackets as they balance, quotes skipped."""
    if text[at] == ">":
        end = text.find("]", at)
        return len(text) if end < 0 else end + 1
    stack: list[str] = []
    while at < len(text):
        c = text[at]
        if c == '"':
            at = _quoted(text, at)
            continue
        if c in _PAIRS:
            stack.append(_PAIRS[c])
        elif c in ")]}":
            if not stack or stack[-1] != c:
                return -1
            stack.pop()
            if not stack:
                return at + 1
        at += 1
    return -1


def _label(text: str) -> str:
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    return re.sub(r"\s+", " ", text.strip("`")).strip()


def _node(body: str, i: int) -> tuple[str, int] | None:
    """A box's id and where what follows it starts."""
    m = _FLOW_ID_RE.match(body, re.compile(r"[ \t\r]*").match(body, i).end())  # type: ignore[union-attr]
    if not m:
        return None
    name, i = m.group(0), m.end()
    if body.startswith("@{", i):
        i = _shape(body, i + 1)
    elif i < len(body) and (body[i] in _PAIRS or body[i] == ">"):
        i = _shape(body, i)
    if i < 0:
        return None
    cls = re.compile(r":::[\w-]+").match(body, i)
    return name, cls.end() if cls else i


def _group(body: str, i: int) -> tuple[list[str], int] | None:
    """`A & B`: the boxes on one end of an arrow."""
    names: list[str] = []
    while True:
        one = _node(body, i)
        if one is None:
            return None
        names.append(one[0])
        more = re.compile(r"\s*&").match(body, one[1])
        if not more:
            return names, one[1]
        i = more.end()


def _link(body: str, i: int) -> tuple[str, str, int] | None:
    """An arrow's id, its words, and where the next box starts."""
    name = words = ""
    m = re.compile(r"\s*([^\s\"@]+)@(?=\s*[-=.xo<~])").match(body, i)
    if m:
        name, i = m.group(1), m.end()
    full = _LINK_RE.match(body, i)
    if full:
        i = full.end()
        said = re.compile(r"\s*\|((?:\"[^\"]*\"|[^|\"])*)\|").match(body, i)
        if said:
            words, i = said.group(1), said.end()
    else:
        for opens, closes in _LINK_OPEN:
            a = opens.match(body, i)
            if a:
                start = a.end()
                z = closes.search(body, _quoted(body, start) if body.startswith('"', start) else start)
                if not z:
                    return None
                words, i = body[start : z.start()], z.end()
                break
        else:
            return None
    return name, _label(words), re.compile(r"\s*").match(body, i).end()  # type: ignore[union-attr]


def _read_flowchart(body: str) -> Graph:
    g = Graph("flowchart")
    n = len(body)
    head = re.match(r"[ \t]*(?:[<>^]|(?:LR|RL|TB|TD|BT|BR|v)\b)?", body)
    at = head.end() if head else 0
    edge_ids: set[str] = set()

    while at < n:
        if body[at] in " \t\r\n;":
            at += 1
            continue
        skip = _FLOW_SKIP_RE.match(body, at)
        if skip:
            at = skip.end()
            continue
        sub = re.compile(r"subgraph\b[ \t]*([^\n;]*)").match(body, at)
        if sub:
            title = sub.group(1).strip()
            named = re.match(r"([^\s\[\"]+)\s*(?:\[.*\]|@\{.*\})?\s*$", title)
            whole = re.match(r"\"([^\"\s]+)\"$", title)
            # A title with a space in it is not an id: Mermaid makes one up.
            if named or whole:
                g.add((named or whole).group(1))  # type: ignore[union-attr]
            at = sub.end()
            continue
        end = re.compile(r"end\b(?=[ \t]*(?:[\n;]|$))").match(body, at)
        if end:
            at = end.end()
            continue
        left = _group(body, at)
        if left is None:
            g.complete = False
            at = body.find("\n", at) if "\n" in body[at:] else n
            continue
        names, i = left
        chain = [names]
        hops: list[tuple[str, str]] = []
        while True:
            hop = _link(body, i)
            if hop is None:
                break
            right = _group(body, hop[2])
            if right is None:
                g.complete = False
                break
            hops.append((hop[0], hop[1]))
            chain.append(right[0])
            i = right[1]
        for names in chain:
            for name in names:
                g.add(name)
        for k, (edge_id, words) in enumerate(hops):
            if edge_id:
                edge_ids.add(edge_id)
            for a in chain[k]:
                for b in chain[k + 1]:
                    g.edges.append(Edge(a, b, edge_id, words))
        rest = re.compile(r"[ \t\r]*(?=[\n;]|$)").match(body, i)
        if rest is None:
            g.complete = False
            nl = body.find("\n", i)
            i = n if nl < 0 else nl
        at = i
    # `e1@{ animate: true }` is about an arrow, not a box.
    g.nodes = [name for name in g.nodes if name not in edge_ids]
    return g


# ---------------------------------------------------------------- by line


def _statements(body: str) -> Iterator[str]:
    for line in body.split("\n"):
        text = re.sub(r"\s%%.*$", "", line).strip()
        if text:
            yield text


_STATE_SKIP_RE = re.compile(
    r"(?:direction|classDef|class|style|click|hide\s+empty|scale|accTitle|accDescr|--\s*$)(?:\b|\s|$)", re.I
)
_STATE_NAME = r"(?:\[\*\]|\[H\*?\]|[^\s:{}<>]+)"


def _read_state(body: str) -> Graph:
    g = Graph("state")
    in_note = False
    for text in _statements(body):
        if in_note:
            in_note = not re.match(r"end\s+note\b", text, re.I)
            continue
        if text == "}" or _STATE_SKIP_RE.match(text):
            continue
        note = re.match(r"note\s+(?:left|right)\s+of\s+\S+\s*(:?)", text, re.I)
        if note:
            in_note = not note.group(1)
            continue
        hop = re.match(
            rf"({_STATE_NAME})(?::::[\w-]+)?\s*-->\s*({_STATE_NAME})(?::::[\w-]+)?\s*(?::(.*))?$", text
        )
        if hop:
            a, b = g.add(hop.group(1)), g.add(hop.group(2))
            g.edges.append(Edge(a, b, "", _label(hop.group(3) or "")))
            continue
        named = re.match(r"state\s+\"[^\"]*\"\s+as\s+([^\s{]+)", text) or re.match(
            rf"state\s+({_STATE_NAME})", text
        )
        one = named or re.match(rf"({_STATE_NAME})(?::::[\w-]+)?\s*(?::.*)?$", text)
        if one:
            g.add(one.group(1))
        else:
            g.complete = False
    return g


_CLASS_NAME = (
    r"(?:`[^`]+`|[^\s`\"~:<|*.(){}\[\]-]+(?:-[^\s`\"~:<|*.(){}\[\]-]+)*)(?:~[^\n]*?~(?=[\s:\"\[{]|$))?"
)
_CLASS_REL_RE = re.compile(
    rf"({_CLASS_NAME})\s*(?:\"[^\"]*\"\s*)?((?:<\||\*|o|<|\(\))?(?:--|\.\.)(?:\|>|\*|o(?=[\s\"])|>|\(\))?)"
    rf"\s*(?:\"[^\"]*\"\s*)?({_CLASS_NAME})\s*(?::(.*))?$"
)
_CLASS_SKIP_RE = re.compile(
    r"(?:direction|classDef|cssClass|style|click|link|callback|note|accTitle|accDescr|<<)(?:\b|\s|$)?", re.I
)


def _class_name(text: str) -> str:
    return re.sub(r"~.*$", "", text).strip("`")


def _read_class(body: str) -> Graph:
    g = Graph("class")
    # A class's members sit in braces and name nothing a path can.
    body = re.sub(r"(class\s[^\n{]*)\{[^}]*\}", r"\1", body)
    for text in _statements(body):
        space = re.match(r"namespace\s+([^\s{]+)", text)
        if text == "}" or space:
            if space:
                g.add(space.group(1))
            continue
        rel = _CLASS_REL_RE.match(text)
        if rel:
            # `()` draws a lollipop: a ring for the interface, no box for it.
            left, right = rel.group(2).startswith("()"), rel.group(2).endswith("()")
            a, b = _class_name(rel.group(1)), _class_name(rel.group(3))
            if not left:
                g.add(a)
            if not right:
                g.add(b)
            if not (left or right):
                g.edges.append(Edge(a, b, "", _label(rel.group(4) or "")))
            continue
        one = re.match(rf"class\s+({_CLASS_NAME})", text) or re.match(rf"({_CLASS_NAME})\s*:", text)
        if one:
            g.add(_class_name(one.group(1)))
        elif not _CLASS_SKIP_RE.match(text):
            g.complete = False
    return g


_ER_NAME = r"(?:\"[^\"]+\"|[^\s\"\[{:]+)"
_ER_REL_RE = re.compile(
    rf"({_ER_NAME})(?:\[[^\]]*\])?\s*(?:[|}}][|o]|[|}}]\||one or (?:zero|more|many)|zero or (?:one|more|many)"
    rf"|only one|many\(\d\)|\d\+|1|u)\s*(?:--|\.\.|to|optionally to)\s*"
    rf"(?:[|o][|{{]|one or (?:zero|more|many)|zero or (?:one|more|many)|only one|many\(\d\)|\d\+|1|u)"
    rf"\s*({_ER_NAME})(?:\[[^\]]*\])?\s*(?::(.*))?$"
)


def _read_er(body: str) -> Graph:
    g = Graph("er")
    body = re.sub(r"\{(?=\s*\n)[^}]*\}", "", body)
    for text in _statements(body):
        if re.match(r"(?:direction|classDef|class|style|accTitle|accDescr|title)\b", text):
            continue
        rel = _ER_REL_RE.match(text)
        if rel:
            a, b = g.add(rel.group(1).strip('"')), g.add(rel.group(2).strip('"'))
            g.edges.append(Edge(a, b, "", _label(rel.group(3) or "")))
            continue
        one = re.match(rf"({_ER_NAME})(?:\[[^\]]*\])?(?::::[\w,-]+)?\s*(?:\{{.*\}})?$", text)
        if one:
            g.add(one.group(1).strip('"'))
        else:
            g.complete = False
    return g


_REQ_NAME = r"(?:\"[^\"]+\"|[^\s\"{:]+)"


def _read_requirement(body: str) -> Graph:
    g = Graph("requirement")
    body = re.sub(r"\{[^}]*\}", "", body)
    for text in _statements(body):
        if re.match(r"(?:direction|classDef|class|style|accTitle|accDescr)\b", text):
            continue
        there = re.match(rf"({_REQ_NAME})\s*-\s*(\w+)\s*->\s*({_REQ_NAME})$", text)
        back = re.match(rf"({_REQ_NAME})\s*<-\s*(\w+)\s*-\s*({_REQ_NAME})$", text)
        rel = there or back
        if rel:
            a, b = rel.group(1).strip('"'), rel.group(3).strip('"')
            if back and not there:
                a, b = b, a
            g.edges.append(Edge(g.add(a), g.add(b), "", rel.group(2)))
            continue
        one = re.match(rf"(?:\w*[Rr]equirement|element|designConstraint)\s+({_REQ_NAME})", text)
        if one:
            g.add(one.group(1).strip('"'))
        else:
            g.complete = False
    return g


_SEQ_SKIP_RE = re.compile(
    r"(?:note|participant|actor|create|destroy|loop|alt|else|opt|par|par_over|and|end|rect|activate|deactivate|"
    r"autonumber|critical|option|break|box|title|accTitle|accDescr|links?|properties|details)\b",
    re.I,
)
_SEQ_ARROW_RE = re.compile(r"-[->)x|/\\]|[/\\|]{1,2}-|<<-")


def _read_sequence(body: str) -> Graph:
    g = Graph("sequence")
    for line in _statements(body):
        for text in re.sub(r"#\w+;", "_", line).split(";"):
            text = text.strip()
            if not text or (_SEQ_SKIP_RE.match(text) and not re.match(r"\w+\s*(?:<<)?-", text)):
                continue
            if _SEQ_ARROW_RE.search(text.split(":", 1)[0]):
                g.messages += 1
            else:
                g.complete = False
    return g


def _read_architecture(body: str) -> Graph:
    g = Graph("architecture")
    edge = re.compile(
        r"([\w-]+)(?:\{group\})?:[LRTB]\s*<?-(?:-|\[([^\]]*)\]-)>?\s*[LRTB]:([\w-]+)(?:\{group\})?$"
    )
    for text in _statements(body):
        one = re.match(r"(?:group|service|junction)\s+([\w-]+)", text)
        hop = edge.match(text)
        if one:
            g.add(one.group(1))
        elif hop:
            g.edges.append(Edge(hop.group(1), hop.group(3), "", _label(hop.group(2) or "")))
        elif not re.match(r"(?:title|accTitle|accDescr)\b", text):
            g.complete = False
    return g


def _read_block(body: str) -> Graph:
    g = Graph("block")
    for text in _statements(body):
        if re.match(r"(?:columns|classDef|class|style)\b|(?:end|block)$", text):
            continue
        # `a["A"]:2` is a width, and `block:G` a box round others.
        text = re.sub(r"^block:", "", text)
        text = re.sub(r"<(\[[^\]]*\])>(\([^)]*\))", r"\1", text)
        text = re.sub(r"(?<=[\w\])}]):\d+(?=\s|$)", "", text)
        text = re.sub(r"(?:^|(?<=\s))space(?=\s|$)", "", text)
        i = 0
        while text[i:].strip():
            one = _node(text, i)
            if one is None:
                g.complete = False
                break
            name, i = g.add(one[0]), one[1]
            while hop := _link(text, i):
                to = _node(text, hop[2])
                if to is None:
                    g.complete = False
                    break
                g.edges.append(Edge(name, g.add(to[0]), "", hop[1]))
                name, i = to
    return g


def _arguments(text: str) -> list[str]:
    parts = re.findall(r"\s*((?:\"[^\"]*\"|[^,\"])*)(?:,|$)", text)
    return [_label(p) for p in parts]


def _read_c4(body: str) -> Graph:
    g = Graph("c4")
    rels: dict[tuple[str, str], Edge] = {}
    for text in _statements(body):
        call = re.match(r"(\w+)\s*\((.*)\)\s*\{?$", text)
        if not call:
            if text not in ("{", "}") and not re.match(r"(?:title|direction|accTitle|accDescr)\b", text):
                g.complete = False
            continue
        word, args = call.group(1), _arguments(call.group(2))
        if word.startswith("Update"):
            continue
        if re.match(r"(?:Bi)?Rel(?:_|Index|$)", word):
            if word == "RelIndex":
                args = args[1:]
            if len(args) > 1:
                # Mermaid keeps one relation for each pair, the last written.
                rels[(args[0], args[1])] = Edge(args[0], args[1], "", args[2] if len(args) > 2 else "")
        elif args:
            g.add(args[0])
    g.edges = list(rels.values())
    return g


def _read_git(body: str) -> Graph:
    """Commits by id. One without an id has no name to give, and still
    stands between the two around it."""
    g = Graph("git")
    body = re.sub(r"^\s*(?:LR|TB|BT)?\s*:?", "", body)
    heads = {"main": ""}
    here = "main"
    for n, text in enumerate(_statements(body)):
        word, _, rest = text.partition(" ")
        rest = rest.strip()
        said = re.search(r"\bid:\s*\"([^\"]*)\"", rest)
        named = re.match(r"\"([^\"]+)\"|(\S+)", rest)
        branch = (named.group(1) or named.group(2)) if named else ""
        if word in ("commit", "merge", "cherry-pick"):
            made = said.group(1) if said and word != "cherry-pick" else f"\0{n}"
            parents = [heads[here]]
            if word == "merge":
                parents.append(heads.get(branch, ""))
                g.complete = g.complete and branch in heads
            elif word == "cherry-pick" and said:
                parents.append(said.group(1))
            if not made.startswith("\0"):
                g.add(made)
            g.edges += [Edge(p, made) for p in parents if p]
            heads[here] = made
        elif word == "branch" and branch:
            heads[branch] = heads[here]
            here = branch
        elif word in ("checkout", "switch") and branch in heads:
            here = branch
        elif word not in ("title", "accTitle:", "accDescr:"):
            g.complete = False
    return g


_READERS = {
    "flowchart": _read_flowchart,
    "state": _read_state,
    "class": _read_class,
    "er": _read_er,
    "requirement": _read_requirement,
    "sequence": _read_sequence,
    "architecture": _read_architecture,
    "block": _read_block,
    "c4": _read_c4,
    "git": _read_git,
}


# ---------------------------------------------------------------- the check


def _nearest(name: str, known: list[str]) -> str:
    folded = {k.lower(): k for k in reversed(known)}
    near = difflib.get_close_matches(name.lower(), list(folded), n=1, cutoff=0.5)
    return f" Did you mean `{folded[near[0]]}`?" if near else ""


def _says(names: list[str], limit: int = 8) -> str:
    shown = ", ".join(f"`{n}`" for n in names[:limit])
    return shown + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _path_issues(g: Graph, path: list, src: str) -> Iterator[str]:
    if g.kind == "sequence":
        for one in path:
            if not isinstance(one, int):
                yield (
                    f"names `{one}`. A sequence diagram's steps are message numbers, because two "
                    f"participants can exchange several: write the message's place, 1 to {g.messages}."
                )
            elif g.complete and not 1 <= one <= g.messages:
                yield (
                    f"names message {one}, and the diagram has {g.messages}. Messages are counted from 1 in "
                    "the order they are written, whatever `autonumber` prints."
                )
        return
    if any(isinstance(one, int) for one in path):
        path = [str(one) for one in path]
    known = set(g.nodes)
    pairs: dict[tuple[str, str], list[Edge]] = {}
    for e in g.edges:
        pairs.setdefault((e.start, e.end), []).append(e)

    def between(a: str, b: str) -> list[Edge]:
        return pairs.get((a, b)) or pairs.get((b, a)) or []

    before = ""
    for i, one in enumerate(path):
        if one not in known:
            around = (path[i - 1], path[i + 1]) if 0 < i < len(path) - 1 else None
            if around and known.issuperset(around):
                # An arrow named between its two ends, by its id or words.
                choice = between(*around)
                if any(one in (e.id, e.label) for e in choice):
                    before = ""
                    continue
                words = [w for e in choice for w in (e.id, e.label) if w]
                near = _nearest(one, words) if words else ""
                if near:
                    yield f"names `{one}` between `{around[0]}` and `{around[1]}`, and no arrow there says it.{near}"
                    before = ""
                    continue
            if g.complete or one not in src:
                yield (
                    f"names `{one}`, which the diagram does not have.{_nearest(one, g.nodes)} "
                    + (f"It has {_says(g.nodes)}." if g.nodes else "Give a commit an `id` to name it.")
                )
            before = ""
            continue
        if before and g.complete and not between(before, one):
            to = [e.end if e.start == before else e.start for e in g.edges if before in (e.start, e.end)]
            to = [name for name in dict.fromkeys(to) if name in known]
            reach = f"`{before}` is joined to {_says(to)}." if to else f"No arrow touches `{before}`."
            yield f"goes from `{before}` to `{one}`, and no arrow joins them. {reach}{_nearest(one, to)}"
        before = one


def step_issues(src: str, steps: object) -> list[tuple[str, str, str]]:
    """(severity, code, message) for each thing in `steps` the diagram cannot show."""
    if not isinstance(steps, list) or not steps:
        return []
    word, _rest = _body(src)
    g = read(src)
    if g is None:
        kinds = list(dict.fromkeys(_KIND_WORDS.values()))
        return [
            (
                "warning",
                "diagram-steps-type",
                f"`steps` on a `{word}` diagram: it has no route to follow, so its sentences are drawn as "
                f"a numbered list and nothing lights. Steps work on a {', '.join(kinds[:-1])} or {kinds[-1]}.",
            )
        ]
    out: list[tuple[str, str, str]] = []
    for n, step in enumerate(steps, 1):
        path = step.get("path") if isinstance(step, dict) else None
        if isinstance(path, list):
            # Anything else in it is the schema's to report.
            names = [one.strip() if isinstance(one, str) else one for one in path if type(one) in (str, int)]
            out += [
                ("warning", "diagram-step-path", f"step {n} {said}") for said in _path_issues(g, names, src)
            ]
    return out
