# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Change single values in a YAML file without disturbing anything else.

PyYAML can't write YAML back with its comments, so instead of loading and dumping
the whole file we find the exact characters of the value (PyYAML's parser reports
where every node starts and ends) and swap just those. Missing keys are added on a
new line, indented to match their neighbours. Comments, blank lines and layout are
left exactly as they were.
"""
from __future__ import annotations

import json
import re
from typing import Any, List, Sequence, Union

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

Key = Union[str, int]
# libyaml is ~15x faster than pure-Python parsing (it matters on a Pi); same node positions
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _compose(text: str):
    return yaml.compose(text, Loader=_LOADER)


def _load(text: str):
    return yaml.load(text, Loader=_LOADER)
_PLAIN = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9 _.&+/\-]*$")


class EditError(ValueError):
    pass


def fmt(value: Any, style: str = "") -> str:
    """A value as YAML text (single line)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(fmt(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join("%s: %s" % (fmt(k), fmt(v)) for k, v in value.items()) + "}"
    s = str(value)
    if style not in ('"', "'") and _PLAIN.match(s) and s == s.strip():
        try:
            if yaml.safe_load(s) == s:          # e.g. not "true", "10", "null"
                return s
        except yaml.YAMLError:
            pass
    return json.dumps(s, ensure_ascii=False)    # JSON strings are valid YAML double-quoted


def _last_leaf(node: Node) -> Node:
    while isinstance(node, (MappingNode, SequenceNode)) and node.value and not node.flow_style:
        last = node.value[-1]
        node = last[1] if isinstance(node, MappingNode) else last
    return node


def _child(node: Node, key: Key):
    if isinstance(node, MappingNode):
        for k, v in node.value:
            if isinstance(k, ScalarNode) and k.value == str(key):
                return v
        return None
    if isinstance(node, SequenceNode):
        if isinstance(key, int) and 0 <= key < len(node.value):
            return node.value[key]
        raise EditError("no list item %r" % (key,))
    raise EditError("can't look inside a plain value for %r" % (key,))


def _nested(keys: Sequence[Key], value: Any, indent: int) -> str:
    """Block lines for keys that don't exist yet, e.g. headlines: / scrollDelay: x."""
    out = []
    for i, k in enumerate(keys):
        pad = " " * (indent + 2 * i)
        if i == len(keys) - 1:
            out.append("%s%s: %s" % (pad, k, fmt(value)))
        else:
            out.append("%s%s:" % (pad, k))
    return "\n".join(out)


def _flow(keys: Sequence[Key], value: Any) -> str:
    if len(keys) == 1:
        return "%s: %s" % (keys[0], fmt(value))
    return "%s: {%s}" % (keys[0], _flow(keys[1:], value))


def set_value(text: str, path: Sequence[Key], value: Any) -> str:
    """Return text with the value at path (e.g. ["boards", 3, "enabled"]) changed."""
    root = _compose(text)
    if root is None:
        raise EditError("empty file")
    node: Node = root
    for depth, key in enumerate(path):
        child = _child(node, key)
        if child is None:                         # key missing: add it here
            if not isinstance(node, MappingNode):
                raise EditError("can't add %r here" % (key,))
            rest = list(path[depth:])
            if node.flow_style:                   # {a: 1, b: 2}  ->  {a: 1, b: 2, new: x}
                close = node.end_mark.index - 1
                while close > 0 and text[close] != "}":
                    close -= 1
                sep = ", " if node.value else ""
                return text[:close].rstrip() + sep + _flow(rest, value) + text[close:]
            if not node.value:
                raise EditError("can't add to an empty section")
            indent = node.value[0][0].start_mark.column
            leaf = _last_leaf(node)
            pos = text.find("\n", leaf.end_mark.index)
            if pos < 0:
                pos = len(text)
            return text[:pos] + "\n" + _nested(rest, value, indent) + text[pos:]
        node = child
    # replace the existing value's characters
    start = node.start_mark.index
    end = _last_leaf(node).end_mark.index if isinstance(node, (MappingNode, SequenceNode)) \
        and not node.flow_style else node.end_mark.index
    style = getattr(node, "style", "") or ""
    return text[:start] + fmt(value, style) + text[end:]


def get_value(data: Any, path: Sequence[Key], default: Any = None) -> Any:
    for key in path:
        try:
            data = data[key]
        except (KeyError, IndexError, TypeError):
            return default
    return data


def apply(text: str, changes: List[tuple]) -> str:
    """Apply several (path, value) changes, then check they all landed."""
    for path, value in changes:
        text = set_value(text, path, value)
    data = _load(text)
    final = {}
    for path, value in changes:
        final[tuple(path)] = value
    for path, value in final.items():
        want = list(value) if isinstance(value, tuple) else value
        if get_value(data, path, object()) != want:
            raise EditError("couldn't set %s" % ".".join(str(p) for p in path))
    return text


def delete_key(text: str, path: Sequence[Key]) -> str:
    """Return text without the key at path (and its value), with the comment lines written
    directly above it (no blank line between, same indentation). A section left empty goes
    too. Nothing changes if the key isn't there."""
    root = _compose(text)
    if root is None:
        return text
    parent: Node = root
    for key in path[:-1]:
        parent = _child(parent, key)
        if parent is None:
            return text
    if not isinstance(parent, MappingNode) or parent.flow_style:
        return text
    pair = next(((k, v) for k, v in parent.value if isinstance(k, ScalarNode) and k.value == str(path[-1])), None)
    if pair is None:
        return text
    if len(parent.value) == 1 and len(path) > 1:
        return delete_key(text, path[:-1])          # its section would be left empty
    k, v = pair
    start = _line_start(text, k.start_mark.index)
    leaf = _last_leaf(v) if isinstance(v, (MappingNode, SequenceNode)) and not v.flow_style else v
    end = text.find("\n", leaf.end_mark.index - (1 if leaf.end_mark.index and text[leaf.end_mark.index - 1] == "\n" else 0))
    end = len(text) if end < 0 else end + 1
    col = k.start_mark.column
    while start > 0:                                  # the comment written for it
        prev = _line_start(text, start - 1)
        line = text[prev:start - 1]
        if line.strip().startswith("#") and not _divider(line) and len(line) - len(line.lstrip()) == col:
            start = prev
        else:
            break
    return text[:start] + text[end:]


def _line_start(text: str, idx: int) -> int:
    return text.rfind("\n", 0, idx) + 1


def _divider(line: str) -> bool:
    t = line.strip()
    return t.startswith("#") and ("---" in t or "===" in t)


def _item_blocks(text: str, seq: SequenceNode) -> List[tuple]:
    """(start, end) character ranges of each list item, including the comment lines
    sitting directly above it (but not section-divider comments like '# ---- RUGBY')."""
    starts = []
    for item in seq.value:
        s = _line_start(text, item.start_mark.index)          # the "  - type: ..." line
        while s > 0:
            prev = _line_start(text, s - 1)
            line = text[prev:s - 1].strip()
            if line.startswith("#") and not _divider(line):
                s = prev
            else:
                break
        starts.append(s)
    blocks = []
    for k, item in enumerate(seq.value):
        if k + 1 < len(starts):
            end = starts[k + 1]
        else:
            end = text.find("\n", _last_leaf(item).end_mark.index)
            end = len(text) if end < 0 else end + 1
        blocks.append((starts[k], end))
    return blocks


def move_item(text: str, path: Sequence[Key], index: int, step: int) -> str:
    """Move one item of the list at path up (step -1) or down (step +1)."""
    root = _compose(text)
    node = root
    for key in path:
        node = _child(node, key)
        if node is None:
            raise EditError("no list at %s" % ".".join(map(str, path)))
    if not isinstance(node, SequenceNode) or node.flow_style:
        raise EditError("can only reorder a normal list")
    other = index + step
    if not (0 <= index < len(node.value) and 0 <= other < len(node.value)):
        raise EditError("already at the %s" % ("top" if step < 0 else "bottom"))
    blocks = _item_blocks(text, node)
    a, b = sorted((index, other))
    (s1, e1), (s2, e2) = blocks[a], blocks[b]
    def split(block):                     # (the item, then blank lines / section dividers after it)
        lines = block.splitlines(True)
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        gap = []
        while lines and (not lines[-1].strip() or _divider(lines[-1])):
            gap.insert(0, lines.pop())
        return "".join(lines), "".join(gap)
    (c1, g1), (c2, g2) = split(text[s1:e1]), split(text[s2:e2])
    new = text[:s1] + c2 + g1 + c1 + g2 + text[e2:]   # spacing stays where it was
    # check: same items, just those two swapped
    before = get_value(_load(text), path)
    after = get_value(_load(new), path)
    want = list(before)
    want[a], want[b] = want[b], want[a]
    if after != want:
        raise EditError("couldn't move that safely")
    return new


def _sequence(text: str, path: Sequence[Key]) -> SequenceNode:
    node = _compose(text)
    for key in path:
        node = _child(node, key)
        if node is None:
            raise EditError("no list at %s" % ".".join(map(str, path)))
    if not isinstance(node, SequenceNode) or node.flow_style or not node.value:
        raise EditError("can only change a normal list")
    return node


def item_indent(text: str, path: Sequence[Key]) -> int:
    """Column of the '-' in front of the list's items."""
    node = _sequence(text, path)
    s = _line_start(text, node.value[0].start_mark.index)
    line = text[s:node.value[0].start_mark.index]
    return line.index("-") if "-" in line else max(0, node.value[0].start_mark.column - 2)


def remove_items(text: str, path: Sequence[Key], indexes: Sequence[int]) -> str:
    """Remove list items (with the comment lines just above them); spacing and
    section-divider comments after them stay where they were."""
    if not indexes:
        return text
    node = _sequence(text, path)
    blocks = _item_blocks(text, node)
    before = get_value(_load(text), path)
    for i in sorted(set(indexes), reverse=True):
        if not 0 <= i < len(blocks):
            raise EditError("no item %d" % i)
        s, e = blocks[i]
        lines = text[s:e].splitlines(True)
        keep = []
        while lines and (not lines[-1].strip() or _divider(lines[-1])):
            keep.insert(0, lines.pop())
        text = text[:s] + "".join(keep) + text[e:]
    after = get_value(_load(text), path)
    want = [v for k, v in enumerate(before) if k not in set(indexes)]
    if after != want:
        raise EditError("couldn't remove those safely")
    return text


def insert_item(text: str, path: Sequence[Key], index: int, block: str, follow: bool = False) -> str:
    """Insert a ready-indented list item (YAML text, may start with comment lines)
    before item `index` (or at the end when index is past the last). follow=True puts
    it straight after item index-1 instead, above any blank lines and section
    dividers ('# ---- FOOTBALL') that follow that item."""
    node = _sequence(text, path)
    blocks = _item_blocks(text, node)
    before = get_value(_load(text), path)
    if not block.endswith("\n"):
        block += "\n"
    if follow and 0 < index <= len(blocks):
        s, e = blocks[index - 1]
        lines = text[s:e].splitlines(True)
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
            text = text[:e] + "\n" + text[e:]
        while lines and (not lines[-1].strip() or _divider(lines[-1])):
            lines.pop()
        pos = s + sum(len(x) for x in lines)
    elif index < len(blocks):
        pos = blocks[index][0]
    else:
        pos = blocks[-1][1]
        if pos > 0 and text[pos - 1] != "\n":
            block = "\n" + block
    text = text[:pos] + block + text[pos:]
    new_item = _load(block.replace("\n" + " " * item_indent(text, path), "\n").lstrip(" "))
    after = get_value(_load(text), path)
    want = list(before)
    want.insert(min(index, len(want)), new_item[0] if isinstance(new_item, list) else new_item)
    if after != want:
        raise EditError("couldn't add that safely")
    return text


def replace_top(text: str, key: str, value: Any, comment: str = "") -> str:
    """Replace a whole top-level section (e.g. profiles:) with `value`, written in block
    style with small items on one line; add it at the end if it isn't there. None removes it."""
    root = _compose(text)
    block = ""
    if value is not None:
        body = yaml.safe_dump({key: value}, sort_keys=False, default_flow_style=None, allow_unicode=True,
                              width=110)
        block = body if body.endswith("\n") else body + "\n"
    node = None
    if isinstance(root, MappingNode):
        for k, v in root.value:
            if getattr(k, "value", None) == key:
                node = (k, v)
                break
    if node is None:
        if not block:
            return text
        lead = ("\n# " + comment + "\n") if comment else "\n"
        return text.rstrip("\n") + "\n" + lead + block
    k, v = node
    start = _line_start(text, k.start_mark.index)
    leaf = _last_leaf(v) if isinstance(v, (MappingNode, SequenceNode)) and not v.flow_style else v
    end = text.find("\n", leaf.end_mark.index)
    end = len(text) if end < 0 else end + 1
    return text[:start] + block + text[end:]
