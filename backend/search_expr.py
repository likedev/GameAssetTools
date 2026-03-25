"""Parse the legacy search expression used in the PySide UI.

Supported:
- | : OR
- & : AND
- Parentheses () with highest precedence

We compile to SQLAlchemy boolean expression using LIKE.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Token:
    kind: str  # WORD, AND, OR, LPAREN, RPAREN
    value: str


def tokenize(s: str) -> list[Token]:
    s = (s or "").strip()
    s = s.replace("（", "(").replace("）", ")")
    out: list[Token] = []
    buf: list[str] = []

    def flush_word():
        nonlocal buf
        w = "".join(buf).strip()
        if w:
            out.append(Token("WORD", w))
        buf = []

    for ch in s:
        if ch in ["&", "|", "(", ")"]:
            flush_word()
            if ch == "&":
                out.append(Token("AND", ch))
            elif ch == "|":
                out.append(Token("OR", ch))
            elif ch == "(":
                out.append(Token("LPAREN", ch))
            elif ch == ")":
                out.append(Token("RPAREN", ch))
        else:
            buf.append(ch)

    flush_word()
    return out


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0

    def peek(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def pop(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    # Grammar:
    # expr   := term (OR term)*
    # term   := factor (AND factor)*
    # factor := WORD | LPAREN expr RPAREN

    def parse_expr(self):
        node = self.parse_term()
        while self.peek() and self.peek().kind == "OR":
            self.pop()
            rhs = self.parse_term()
            node = ("OR", node, rhs)
        return node

    def parse_term(self):
        node = self.parse_factor()
        while self.peek() and self.peek().kind == "AND":
            self.pop()
            rhs = self.parse_factor()
            node = ("AND", node, rhs)
        return node

    def parse_factor(self):
        tok = self.peek()
        if tok is None:
            return None
        if tok.kind == "WORD":
            self.pop()
            return ("WORD", tok.value)
        if tok.kind == "LPAREN":
            self.pop()
            node = self.parse_expr()
            if not self.peek() or self.peek().kind != "RPAREN":
                # tolerate missing )
                return node
            self.pop()
            return node
        # tolerate stray operators
        self.pop()
        return None


def parse_search_tree(query: str):
    tokens = tokenize(query)
    if not tokens:
        return None
    p = Parser(tokens)
    return p.parse_expr()

