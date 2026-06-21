"""
ll1_parser.py
-------------
Builds the LL(1) predictive parsing table from FIRST/FOLLOW sets and
runs a stack-based predictive parse on an input string, producing a
step-by-step trace.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple
from grammar import Grammar, EPSILON, END_MARKER, is_terminal
from first_follow import compute_first_sets, compute_follow_sets, first_of_string


@dataclass
class LL1Result:
    table: Dict[Tuple[str, str], List[str]]  # (NT, terminal) -> rhs (production)
    conflicts: List[str]
    first: Dict[str, Set[str]]
    follow: Dict[str, Set[str]]
    is_ll1: bool


def build_ll1_table(g: Grammar) -> LL1Result:
    """
    Builds M[NT, terminal] -> production.
    For A -> alpha: add entry for every t in FIRST(alpha); if alpha is
    nullable, also add entries for every t in FOLLOW(A). Same cell
    getting two different productions = LL(1) conflict.
    """
    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)

    table: Dict[Tuple[str, str], List[str]] = {}
    conflicts: List[str] = []

    for nt in g.non_terminals:
        for rhs in g.productions[nt]:
            rhs_first = first_of_string(g, [] if rhs == [EPSILON] else rhs, first)

            for term in (rhs_first - {EPSILON}):
                key = (nt, term)
                if key in table and table[key] != rhs:
                    conflicts.append(
                        f"Conflict at [{nt}, {term}]: '{nt} -> {' '.join(table[key])}' "
                        f"vs '{nt} -> {' '.join(rhs)}'"
                    )
                else:
                    table[key] = rhs

            if EPSILON in rhs_first:  # alpha can vanish -> also use FOLLOW(nt)
                for term in follow[nt]:
                    key = (nt, term)
                    if key in table and table[key] != rhs:
                        conflicts.append(
                            f"Conflict at [{nt}, {term}]: '{nt} -> {' '.join(table[key])}' "
                            f"vs '{nt} -> {' '.join(rhs)}'"
                        )
                    else:
                        table[key] = rhs

    return LL1Result(
        table=table,
        conflicts=conflicts,
        first=first,
        follow=follow,
        is_ll1=(len(conflicts) == 0),
    )


@dataclass
class ParseStep:
    stack: str
    input_remaining: str
    action: str


def parse_string_ll1(g: Grammar, ll1: LL1Result, input_tokens: List[str]) -> Tuple[bool, List[ParseStep]]:
    """
    Table-driven LL(1) parse using an explicit stack (no recursion).
    Stack starts as [$, StartSymbol]; input_tokens should NOT include
    the trailing '$', it is added automatically.
    Returns (accepted, trace_steps).
    """
    tokens = input_tokens + [END_MARKER]
    stack = [END_MARKER, g.start_symbol]
    pos = 0
    trace: List[ParseStep] = []

    def fmt_stack(s):
        return " ".join(reversed(s))  # display top-of-stack first

    while True:
        top = stack[-1]
        cur = tokens[pos]
        remaining = " ".join(tokens[pos:])

        if top == END_MARKER and cur == END_MARKER:
            trace.append(ParseStep(fmt_stack(stack), remaining, "ACCEPT"))
            return True, trace

        if is_terminal(g, top) or top == END_MARKER:
            # top is terminal: must match current input exactly
            if top == cur:
                trace.append(ParseStep(fmt_stack(stack), remaining, f"match '{top}'"))
                stack.pop()
                pos += 1
            else:
                trace.append(ParseStep(fmt_stack(stack), remaining,
                                        f"ERROR: expected '{top}' but found '{cur}'"))
                return False, trace
        else:
            # top is non-terminal: look up table[top, cur] and expand
            key = (top, cur)
            if key not in ll1.table:
                trace.append(ParseStep(fmt_stack(stack), remaining,
                                        f"ERROR: no rule for [{top}, {cur}]"))
                return False, trace
            rhs = ll1.table[key]
            action_str = f"{top} -> {' '.join(rhs)}"
            trace.append(ParseStep(fmt_stack(stack), remaining, action_str))
            stack.pop()
            if rhs != [EPSILON]:
                for sym in reversed(rhs):  # push reversed so leftmost ends up on top
                    stack.append(sym)
