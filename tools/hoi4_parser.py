#!/usr/bin/env python3
"""Clausewitz PDX script AST parser and HOI4 localisation (.yml) strict parser.

Provides deterministic lexing/parsing with exact (file, line, col) diagnostics,
supporting HOI4 1.19.2 syntax (=, ?=, !=, <=, >=, <, >, quoted strings, @macros,
nested blocks, mixed arrays) and strict UTF-8-BOM localisation validation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator, Union


@dataclass
class ParseError:
    path: str
    line: int
    col: int
    code: str
    message: str
    severity: str = "error"


@dataclass
class Token:
    kind: str  # IDENT, STRING, OP, LBRACE, RBRACE
    value: str
    line: int
    col: int
    quoted: bool = False


@dataclass
class BareValueNode:
    value: str
    quoted: bool
    line: int
    col: int


@dataclass
class AssignmentNode:
    key: str
    op: str
    value: Union["BlockNode", BareValueNode]
    line: int
    col: int
    key_quoted: bool = False


@dataclass
class BlockNode:
    items: list[Union[AssignmentNode, BareValueNode]] = field(default_factory=list)
    line: int = 1
    col: int = 1

    def get(self, key: str) -> Union["BlockNode", BareValueNode, None]:
        for item in self.items:
            if isinstance(item, AssignmentNode) and item.key == key:
                return item.value
        return None

    def get_all(self, key: str) -> list[AssignmentNode]:
        return [
            item
            for item in self.items
            if isinstance(item, AssignmentNode) and item.key == key
        ]

    def assignments(self) -> Iterator[AssignmentNode]:
        for item in self.items:
            if isinstance(item, AssignmentNode):
                yield item

    def bare_values(self) -> Iterator[BareValueNode]:
        for item in self.items:
            if isinstance(item, BareValueNode):
                yield item


OPS_TWO = {"?=", "!=", "<=", ">="}
OPS_ONE = {"=", "<", ">"}
DELIMS = {"{", "}", "=", "<", ">", "!", "?"}


def lex(text: str, path: str = "<string>") -> tuple[list[Token], list[ParseError]]:
    """Lex PDX script text into tokens, recording exact line/column positions."""
    if text.startswith("\ufeff"):
        text = text[1:]
    tokens: list[Token] = []
    errors: list[ParseError] = []
    n = len(text)
    i = 0
    line = 1
    col = 1

    while i < n:
        ch = text[i]
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue
        if ch in (" ", "\t", "\r"):
            i += 1
            col += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "{":
            tokens.append(Token("LBRACE", "{", line, col))
            i += 1
            col += 1
            continue
        if ch == "}":
            tokens.append(Token("RBRACE", "}", line, col))
            i += 1
            col += 1
            continue
        if ch == '"':
            start_line, start_col = line, col
            i += 1
            col += 1
            buf: list[str] = []
            closed = False
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    if nxt in ('"', "\\", "n", "t"):
                        buf.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
                        i += 2
                        col += 2
                        continue
                if c == '"':
                    i += 1
                    col += 1
                    closed = True
                    break
                if c == "\n":
                    # Clausewitz strings rarely span lines; track line accurately
                    buf.append(c)
                    i += 1
                    line += 1
                    col = 1
                    continue
                buf.append(c)
                i += 1
                col += 1
            if not closed:
                errors.append(
                    ParseError(path, start_line, start_col, "UNCLOSED_STRING", "Unclosed quoted string")
                )
            tokens.append(Token("STRING", "".join(buf), start_line, start_col, quoted=True))
            continue

        two = text[i : i + 2]
        if two in OPS_TWO:
            tokens.append(Token("OP", two, line, col))
            i += 2
            col += 2
            continue
        if ch in OPS_ONE:
            tokens.append(Token("OP", ch, line, col))
            i += 1
            col += 1
            continue

        # Bare token: read until whitespace, #, {, }, ", or operator boundary
        start_col = col
        start_i = i
        while i < n:
            c = text[i]
            if c in (" ", "\t", "\r", "\n", "#", "{", "}", '"', "=", "<", ">"):
                break
            if text[i : i + 2] in OPS_TWO:
                break
            i += 1
            col += 1
        word = text[start_i:i]
        tokens.append(Token("IDENT", word, line, start_col, quoted=False))

    return tokens, errors


def parse_pdx(text: str, path: str = "<string>") -> tuple[BlockNode, list[ParseError]]:
    """Parse PDX script text into an AST BlockNode plus deterministic errors."""
    tokens, errors = lex(text, path)
    pos = 0
    n = len(tokens)

    def parse_block(is_root: bool, open_line: int, open_col: int) -> BlockNode:
        nonlocal pos
        items: list[Union[AssignmentNode, BareValueNode]] = []
        while pos < n:
            tok = tokens[pos]
            if tok.kind == "RBRACE":
                if is_root:
                    errors.append(
                        ParseError(path, tok.line, tok.col, "UNEXPECTED_RBRACE", "Unexpected closing brace '}'")
                    )
                    pos += 1
                    continue
                pos += 1
                return BlockNode(items=items, line=open_line, col=open_col)

            if tok.kind == "LBRACE":
                # Anonymous block inside a list (rare, e.g., color arrays or positional lists)
                pos += 1
                sub = parse_block(False, tok.line, tok.col)
                items.append(AssignmentNode(key="", op="", value=sub, line=tok.line, col=tok.col))
                continue

            if tok.kind == "OP":
                errors.append(
                    ParseError(
                        path,
                        tok.line,
                        tok.col,
                        "UNEXPECTED_OPERATOR",
                        f"Unexpected operator '{tok.value}' without left-hand key",
                    )
                )
                pos += 1
                continue

            # tok is IDENT or STRING
            pos += 1
            if pos < n and tokens[pos].kind == "OP":
                op_tok = tokens[pos]
                pos += 1
                if pos >= n:
                    errors.append(
                        ParseError(
                            path,
                            op_tok.line,
                            op_tok.col,
                            "MISSING_VALUE",
                            f"Missing value after '{tok.value} {op_tok.value}'",
                        )
                    )
                    break
                val_tok = tokens[pos]
                if val_tok.kind == "LBRACE":
                    pos += 1
                    val_node = parse_block(False, val_tok.line, val_tok.col)
                    items.append(
                        AssignmentNode(
                            key=tok.value,
                            op=op_tok.value,
                            value=val_node,
                            line=tok.line,
                            col=tok.col,
                            key_quoted=tok.quoted,
                        )
                    )
                elif val_tok.kind == "RBRACE":
                    errors.append(
                        ParseError(
                            path,
                            val_tok.line,
                            val_tok.col,
                            "MISSING_VALUE",
                            f"Missing value before '}}' for key '{tok.value}'",
                        )
                    )
                    # Do not consume RBRACE; outer block will close cleanly
                elif val_tok.kind in ("IDENT", "STRING"):
                    pos += 1
                    items.append(
                        AssignmentNode(
                            key=tok.value,
                            op=op_tok.value,
                            value=BareValueNode(
                                value=val_tok.value,
                                quoted=val_tok.quoted,
                                line=val_tok.line,
                                col=val_tok.col,
                            ),
                            line=tok.line,
                            col=tok.col,
                            key_quoted=tok.quoted,
                        )
                    )
                else:
                    errors.append(
                        ParseError(
                            path,
                            val_tok.line,
                            val_tok.col,
                            "INVALID_VALUE",
                            f"Unexpected token '{val_tok.value}' as value for '{tok.value}'",
                        )
                    )
                    pos += 1
            else:
                items.append(
                    BareValueNode(
                        value=tok.value,
                        quoted=tok.quoted,
                        line=tok.line,
                        col=tok.col,
                    )
                )

        if not is_root:
            errors.append(
                ParseError(path, open_line, open_col, "UNCLOSED_LBRACE", "Unclosed opening brace '{'")
            )
        return BlockNode(items=items, line=open_line, col=open_col)

    root = parse_block(True, 1, 1)
    return root, errors


def parse_pdx_file(path: str) -> tuple[BlockNode, list[ParseError]]:
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return BlockNode(), [
            ParseError(path, 1, 1, "INVALID_ENCODING", f"File is not valid UTF-8: {exc}")
        ]
    return parse_pdx(text, path=path)


def parse_loc_yml(raw: bytes, path: str = "<string>") -> tuple[str | None, dict[str, tuple[int, str]], list[ParseError]]:
    """Strictly parse HOI4 localisation .yml bytes (checks UTF-8 BOM, header, quotes, duplicates)."""
    errors: list[ParseError] = []
    if not raw.startswith(b"\xef\xbb\xbf"):
        errors.append(
            ParseError(path, 1, 1, "MISSING_UTF8_BOM", "Localisation .yml must start with UTF-8 BOM (EF BB BF)")
        )
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(ParseError(path, 1, 1, "INVALID_ENCODING", f"Invalid UTF-8: {exc}"))
            return None, {}, errors
    else:
        try:
            text = raw[3:].decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(ParseError(path, 1, 1, "INVALID_ENCODING", f"Invalid UTF-8: {exc}"))
            return None, {}, errors

    lang: str | None = None
    entries: dict[str, tuple[int, str]] = {}
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if lang is None:
            # Expect l_<language>:
            if stripped.endswith(":") and stripped[:-1].startswith("l_") and " " not in stripped[:-1]:
                lang = stripped[:-1]
                continue
            errors.append(
                ParseError(
                    path,
                    lineno,
                    1,
                    "MISSING_LOC_HEADER",
                    f"Expected language header like 'l_simp_chinese:', got '{stripped}'",
                )
            )
            # Recover if possible
            if ":" in stripped and stripped.split(":", 1)[0].startswith("l_"):
                lang = stripped.split(":", 1)[0]
                continue

        # Entry line: <indent><key>:<opt_num> "<value>" [# comment]
        # Allow leading whitespace, key up to ':'
        if ":" not in stripped:
            errors.append(
                ParseError(path, lineno, 1, "INVALID_LOC_LINE", f"Missing ':' in localisation entry: {stripped}")
            )
            continue
        key_part, rest = stripped.split(":", 1)
        key = key_part.strip()
        if not key or any(c.isspace() for c in key):
            errors.append(
                ParseError(path, lineno, 1, "INVALID_LOC_KEY", f"Invalid localisation key '{key}'")
            )
            continue

        # Parse optional version integer and quoted string
        rest_s = rest.lstrip()
        idx = 0
        while idx < len(rest_s) and rest_s[idx].isdigit():
            idx += 1
        after_ver = rest_s[idx:].lstrip()
        if not after_ver.startswith('"'):
            errors.append(
                ParseError(
                    path,
                    lineno,
                    1,
                    "MISSING_LOC_QUOTE",
                    f"Expected quoted value after '{key}:', got '{after_ver}'",
                )
            )
            continue

        # Scan quoted string supporting \" escape
        val_buf: list[str] = []
        j = 1
        closed = False
        while j < len(after_ver):
            c = after_ver[j]
            if c == "\\" and j + 1 < len(after_ver):
                val_buf.append(after_ver[j + 1])
                j += 2
                continue
            if c == '"':
                closed = True
                j += 1
                break
            val_buf.append(c)
            j += 1
        if not closed:
            errors.append(
                ParseError(path, lineno, 1, "UNCLOSED_LOC_QUOTE", f"Unclosed quote for key '{key}'")
            )
            continue
        trailing = after_ver[j:].strip()
        if trailing and not trailing.startswith("#"):
            errors.append(
                ParseError(
                    path,
                    lineno,
                    1,
                    "TRAILING_LOC_CHARS",
                    f"Unexpected trailing characters after closing quote for '{key}': '{trailing}'",
                )
            )
        if key in entries:
            errors.append(
                ParseError(
                    path,
                    lineno,
                    1,
                    "DUPLICATE_LOC_KEY",
                    f"Duplicate localisation key '{key}' (first defined at line {entries[key][0]})",
                    severity="warning",
                )
            )
        entries[key] = (lineno, "".join(val_buf))

    return lang, entries, errors


def parse_loc_file(path: str) -> tuple[str | None, dict[str, tuple[int, str]], list[ParseError]]:
    with open(path, "rb") as fh:
        raw = fh.read()
    return parse_loc_yml(raw, path=path)
