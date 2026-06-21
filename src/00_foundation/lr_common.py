"""
lr_common.py
------------
Shared machinery for LR(0), SLR(1), CLR(1) and LALR(1):
- Item representation (production index, dot position, optional lookahead)
- closure() / goto() for LR(0) items (used by LR0 and SLR1)
- closure() / goto() for LR(1) items (used by CLR1, and as the basis for LALR1)
- canonical collection construction

Productions are referred to by index into g.ordered_productions, with an
extra augmented production index 0: S' -> S prepended conceptually.
"""

from dataclasses import dataclass
from typing import Dict, List, Set, Tuple, FrozenSet
from grammar import Grammar, EPSILON, END_MARKER, is_terminal
from first_follow import compute_first_sets, first_of_string


@dataclass(frozen=True)
class AugmentedGrammar:
    """Grammar wrapped with augmented start production S' -> S at index 0."""
    g: Grammar
    new_start: str
    productions: Tuple[Tuple[str, Tuple[str, ...]], ...]  # index 0 = S' -> S

    def prod(self, idx: int) -> Tuple[str, Tuple[str, ...]]:
        return self.productions[idx]


def augment_grammar(g: Grammar) -> AugmentedGrammar:
    """Adds S' -> S as production 0; reducing this with lookahead '$' = ACCEPT."""
    new_start = g.augmented_start()
    prods: List[Tuple[str, Tuple[str, ...]]] = [(new_start, (g.start_symbol,))]
    for lhs, rhs in g.ordered_productions:
        rhs_t = tuple() if rhs == [EPSILON] else tuple(rhs)
        prods.append((lhs, rhs_t))
    return AugmentedGrammar(g=g, new_start=new_start, productions=tuple(prods))


# ---------- LR(0) items ----------
# An LR(0) item is (prod_index, dot_position)
LR0Item = Tuple[int, int]


def lr0_closure(ag: AugmentedGrammar, items: Set[LR0Item]) -> FrozenSet[LR0Item]:
    """CLOSURE(I): if dot is before non-terminal B, add every B -> .gamma item."""
    items = set(items)
    changed = True
    while changed:
        changed = False
        for (p_idx, dot) in list(items):
            lhs, rhs = ag.prod(p_idx)
            if dot < len(rhs):
                sym = rhs[dot]  # symbol right after the dot
                if sym in ag.g.non_terminals:
                    for j, (jlhs, jrhs) in enumerate(ag.productions):
                        if jlhs == sym:
                            new_item = (j, 0)
                            if new_item not in items:
                                items.add(new_item)
                                changed = True
    return frozenset(items)


def lr0_goto(ag: AugmentedGrammar, items: FrozenSet[LR0Item], symbol: str) -> FrozenSet[LR0Item]:
    """GOTO(I, X): advance the dot over X, then take closure."""
    moved = set()
    for (p_idx, dot) in items:
        lhs, rhs = ag.prod(p_idx)
        if dot < len(rhs) and rhs[dot] == symbol:
            moved.add((p_idx, dot + 1))
    return lr0_closure(ag, moved)


def all_grammar_symbols(ag: AugmentedGrammar) -> List[str]:
    syms = list(ag.g.non_terminals) + list(ag.g.terminals)
    return syms


def build_lr0_automaton(ag: AugmentedGrammar):
    """
    Builds the LR(0) canonical collection (BFS over GOTO transitions).
    Returns (states, transitions)
      states: list of frozensets of LR0Item, index = state number
      transitions: dict[(state_idx, symbol)] = state_idx
    State 0 = closure({(0,0)})
    """
    start_item = (0, 0)
    start_state = lr0_closure(ag, {start_item})
    states: List[FrozenSet[LR0Item]] = [start_state]
    state_index: Dict[FrozenSet[LR0Item], int] = {start_state: 0}
    transitions: Dict[Tuple[int, str], int] = {}

    symbols = all_grammar_symbols(ag)
    worklist = [0]
    while worklist:
        i = worklist.pop()
        state = states[i]
        for sym in symbols:
            tgt = lr0_goto(ag, state, sym)
            if not tgt:
                continue
            if tgt not in state_index:
                state_index[tgt] = len(states)
                states.append(tgt)
                worklist.append(state_index[tgt])
            transitions[(i, sym)] = state_index[tgt]
    return states, transitions


# ---------- LR(1) items ----------
# An LR(1) item is (prod_index, dot_position, lookahead_terminal)
LR1Item = Tuple[int, int, str]


def lr1_closure(ag: AugmentedGrammar, items: Set[LR1Item], first: Dict[str, Set[str]]) -> FrozenSet[LR1Item]:
    """Same as lr0_closure, but also computes the correct lookahead for new items."""
    items = set(items)
    changed = True
    while changed:
        changed = False
        for (p_idx, dot, la) in list(items):
            lhs, rhs = ag.prod(p_idx)
            if dot < len(rhs):
                sym = rhs[dot]
                if sym in ag.g.non_terminals:
                    beta = list(rhs[dot + 1:])
                    beta_la = first_of_string(ag.g, beta + [la], first)  # FIRST(beta + la)
                    for b in beta_la:
                        if b == EPSILON:
                            continue
                        for j, (jlhs, jrhs) in enumerate(ag.productions):
                            if jlhs == sym:
                                new_item = (j, 0, b)
                                if new_item not in items:
                                    items.add(new_item)
                                    changed = True
    return frozenset(items)


def lr1_goto(ag: AugmentedGrammar, items: FrozenSet[LR1Item], symbol: str,
             first: Dict[str, Set[str]]) -> FrozenSet[LR1Item]:
    """GOTO for LR(1) items; lookahead carries over unchanged."""
    moved = set()
    for (p_idx, dot, la) in items:
        lhs, rhs = ag.prod(p_idx)
        if dot < len(rhs) and rhs[dot] == symbol:
            moved.add((p_idx, dot + 1, la))
    return lr1_closure(ag, moved, first)


def build_lr1_automaton(ag: AugmentedGrammar, first: Dict[str, Set[str]]):
    """
    Builds the canonical LR(1) collection (used by CLR(1) directly,
    and as the starting point for LALR(1) merging).
    Returns (states, transitions) for the canonical LR(1) collection.
    State 0 = closure({(0,0,'$')})
    """
    start_item = (0, 0, END_MARKER)
    start_state = lr1_closure(ag, {start_item}, first)
    states: List[FrozenSet[LR1Item]] = [start_state]
    state_index: Dict[FrozenSet[LR1Item], int] = {start_state: 0}
    transitions: Dict[Tuple[int, str], int] = {}

    symbols = all_grammar_symbols(ag)
    worklist = [0]
    while worklist:
        i = worklist.pop()
        state = states[i]
        for sym in symbols:
            tgt = lr1_goto(ag, state, sym, first)
            if not tgt:
                continue
            if tgt not in state_index:
                state_index[tgt] = len(states)
                states.append(tgt)
                worklist.append(state_index[tgt])
            transitions[(i, sym)] = state_index[tgt]
    return states, transitions


def item_to_str(ag: AugmentedGrammar, item) -> str:
    """Pretty-prints an item as 'A -> alpha . beta' (LR0) or '... , la' (LR1)."""
    if len(item) == 2:
        p_idx, dot = item
        lhs, rhs = ag.prod(p_idx)
        rhs_list = list(rhs)
        rhs_list.insert(dot, ".")
        body = " ".join(rhs_list) if rhs_list != ["."] else ". " + EPSILON
        if not rhs:
            body = "."
        return f"{lhs} -> {body}"
    else:
        p_idx, dot, la = item
        lhs, rhs = ag.prod(p_idx)
        rhs_list = list(rhs)
        rhs_list.insert(dot, ".")
        body = " ".join(rhs_list) if rhs else "."
        return f"{lhs} -> {body} , {la}"
