"""
first_follow.py
----------------
Computes FIRST() and FOLLOW() sets for every non-terminal of a grammar,
plus a helper to compute FIRST() of an arbitrary string of symbols
(needed by LL(1) table construction and LR(1)/LALR(1) lookahead closure).
"""

from typing import Dict, List, Set
from grammar import Grammar, EPSILON, END_MARKER, is_terminal


def compute_first_sets(g: Grammar) -> Dict[str, Set[str]]:
    """Computes FIRST(A) for every non-terminal using fixed-point iteration."""
    first: Dict[str, Set[str]] = {nt: set() for nt in g.non_terminals}

    changed = True
    while changed:  # repeat until no FIRST set grows anymore
        changed = False
        for nt in g.non_terminals:
            for rhs in g.productions[nt]:
                # A -> eps
                if rhs == [EPSILON]:
                    if EPSILON not in first[nt]:
                        first[nt].add(EPSILON)
                        changed = True
                    continue

                add_epsilon = True  # true only if whole rhs can vanish
                for sym in rhs:
                    if is_terminal(g, sym):
                        # terminal starts the production, stop here
                        if sym not in first[nt]:
                            first[nt].add(sym)
                            changed = True
                        add_epsilon = False
                        break
                    else:
                        # non-terminal: merge its FIRST (minus eps)
                        sym_first = first.get(sym, set())
                        before = len(first[nt])
                        first[nt].update(sym_first - {EPSILON})
                        if len(first[nt]) != before:
                            changed = True
                        if EPSILON not in sym_first:
                            add_epsilon = False
                            break
                if add_epsilon:  # every symbol could vanish to eps
                    if EPSILON not in first[nt]:
                        first[nt].add(EPSILON)
                        changed = True
    return first


def first_of_string(g: Grammar, symbols: List[str], first: Dict[str, Set[str]]) -> Set[str]:
    """FIRST of a sequence of symbols, reusing per-non-terminal FIRST sets."""
    result: Set[str] = set()
    if not symbols:
        result.add(EPSILON)
        return result

    add_epsilon = True
    for sym in symbols:
        if sym == EPSILON:
            continue
        if is_terminal(g, sym):
            result.add(sym)
            add_epsilon = False
            break
        else:
            sym_first = first.get(sym, set())
            result.update(sym_first - {EPSILON})
            if EPSILON not in sym_first:
                add_epsilon = False
                break
    if add_epsilon:
        result.add(EPSILON)
    return result


def compute_follow_sets(g: Grammar, first: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    """Computes FOLLOW(A): terminals that can appear right after A."""
    follow: Dict[str, Set[str]] = {nt: set() for nt in g.non_terminals}
    follow[g.start_symbol].add(END_MARKER)  # $ always follows the start symbol

    changed = True
    while changed:
        changed = False
        for nt in g.non_terminals:
            for rhs in g.productions[nt]:
                if rhs == [EPSILON]:
                    continue
                for i, sym in enumerate(rhs):
                    if sym not in g.non_terminals:
                        continue
                    beta = rhs[i + 1:]                 # tokens after sym
                    beta_first = first_of_string(g, beta, first)
                    before = len(follow[sym])
                    follow[sym].update(beta_first - {EPSILON})
                    # if beta vanishes (or is empty), FOLLOW(nt) applies too
                    if EPSILON in beta_first or not beta:
                        follow[sym].update(follow[nt])
                    if len(follow[sym]) != before:
                        changed = True
    return follow
