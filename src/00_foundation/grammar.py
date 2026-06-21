"""
grammar.py
----------
Parses a context-free grammar typed by the user into an internal
representation: list of productions, set of terminals, set of
non-terminals, and the start symbol.

Grammar input format expected from the user (one non-terminal per line):

    E -> E + T | T
    T -> T * F | F
    F -> ( E ) | id

Rules:
- Non-terminals: any token that appears on the LEFT side of some "->".
- Terminals: every other token (including 'id', '+', '(', etc.)
- Epsilon / empty production: write as  eps  or  epsilon  or  ε
- Tokens are separated by spaces, so multi-character terminals like
  'id', 'num', 'if' work fine as long as they are space separated.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Tuple

EPSILON = "ε"
EPS_ALIASES = {"eps", "epsilon", "ε"}
END_MARKER = "$"


@dataclass
class Grammar:
    start_symbol: str = ""
    non_terminals: List[str] = field(default_factory=list)
    terminals: List[str] = field(default_factory=list)
    # productions: dict NT -> list of productions, each production is a list of tokens
    productions: Dict[str, List[List[str]]] = field(default_factory=dict)
    # flat ordered list of (lhs, rhs) used for numbering productions consistently
    ordered_productions: List[Tuple[str, List[str]]] = field(default_factory=list)

    def production_list_for(self, nt: str):
        return self.productions.get(nt, [])

    def all_productions(self) -> List[Tuple[str, List[str]]]:
        """Returns list of (lhs, rhs) tuples in a stable, numbered order."""
        return self.ordered_productions

    def augmented_start(self) -> str:
        """Returns a fresh start symbol name not already used, e.g. S'"""
        candidate = self.start_symbol + "'"
        while candidate in self.non_terminals:
            candidate += "'"
        return candidate

    def pretty(self) -> str:
        lines = []
        for nt in self.non_terminals:
            rhs_strs = []
            for rhs in self.productions[nt]:
                if rhs == [EPSILON]:
                    rhs_strs.append(EPSILON)
                else:
                    rhs_strs.append(" ".join(rhs))
            lines.append(f"{nt} -> " + " | ".join(rhs_strs))
        return "\n".join(lines)


class GrammarError(Exception):
    pass


def parse_grammar(text: str) -> Grammar:
    """
    Parses raw grammar text typed by the user into a Grammar object.
    Raises GrammarError with a helpful message on malformed input.
    """
    text = text.strip()
    if not text:
        raise GrammarError("Grammar text is empty. Please enter at least one production.")

    lines = [ln.strip() for ln in text.splitlines() if ln.strip() != ""]

    g = Grammar()
    non_terminals_in_order: List[str] = []

    raw_rules: List[Tuple[str, List[List[str]]]] = []

    for line_no, line in enumerate(lines, start=1):
        if "->" not in line:
            raise GrammarError(
                f"Line {line_no}: missing '->'. Expected format 'A -> alpha | beta'."
            )
        lhs_part, rhs_part = line.split("->", 1)
        lhs = lhs_part.strip()
        if lhs == "" or " " in lhs:
            raise GrammarError(
                f"Line {line_no}: left-hand side must be a single non-terminal symbol, got '{lhs_part.strip()}'."
            )

        if lhs not in non_terminals_in_order:
            non_terminals_in_order.append(lhs)

        alt_strs = [a.strip() for a in rhs_part.split("|")]
        alt_tokens: List[List[str]] = []
        for alt in alt_strs:
            if alt == "":
                raise GrammarError(f"Line {line_no}: empty alternative for '{lhs}'.")
            tokens = alt.split()
            norm_tokens = []
            for tok in tokens:
                if tok.lower() in EPS_ALIASES:
                    norm_tokens.append(EPSILON)
                else:
                    norm_tokens.append(tok)
            if EPSILON in norm_tokens and len(norm_tokens) > 1:
                raise GrammarError(
                    f"Line {line_no}: epsilon must be the only symbol in its alternative."
                )
            alt_tokens.append(norm_tokens)
        raw_rules.append((lhs, alt_tokens))

    # merge multiple lines for the same non-terminal (A -> x  ... later  A -> y)
    merged: Dict[str, List[List[str]]] = {}
    for lhs, alts in raw_rules:
        merged.setdefault(lhs, [])
        merged[lhs].extend(alts)

    g.non_terminals = non_terminals_in_order
    g.start_symbol = non_terminals_in_order[0]
    g.productions = merged

    # Determine terminals = every token used that is not a non-terminal and not epsilon
    terminal_set: Set[str] = set()
    for nt, alts in merged.items():
        for rhs in alts:
            for tok in rhs:
                if tok == EPSILON:
                    continue
                if tok not in g.non_terminals:
                    terminal_set.add(tok)

    # Validate: every non-terminal referenced on RHS must be defined (warn, not hard error,
    # since some grammars reference terminals that look like identifiers)
    g.terminals = sorted(terminal_set)

    # Build ordered/numbered production list: A -> alpha
    ordered: List[Tuple[str, List[str]]] = []
    for nt in g.non_terminals:
        for rhs in g.productions[nt]:
            ordered.append((nt, rhs))
    g.ordered_productions = ordered

    return g


def is_terminal(grammar: Grammar, symbol: str) -> bool:
    if symbol == EPSILON:
        return False
    return symbol not in grammar.non_terminals


def is_non_terminal(grammar: Grammar, symbol: str) -> bool:
    return symbol in grammar.non_terminals
