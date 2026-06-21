"""
clr1_parser.py
--------------
Builds the CLR(1) (canonical LR(1)) ACTION/GOTO table from the full
LR(1) canonical collection (lookahead embedded in each item).
This is the most powerful of the five techniques but produces the
largest number of states.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple
from grammar import Grammar, EPSILON, END_MARKER
from lr_common import AugmentedGrammar, augment_grammar, build_lr1_automaton
from first_follow import compute_first_sets
from lr0_parser import LRTableResult


def build_clr1_table(g: Grammar) -> LRTableResult:
    """Reduce only on the item's own exact lookahead -- most precise, most states."""
    ag = augment_grammar(g)
    first = compute_first_sets(g)
    states, transitions = build_lr1_automaton(ag, first)

    action: Dict[Tuple[int, str], tuple] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    for i, state in enumerate(states):
        for (frm, sym), to in transitions.items():
            if frm != i:
                continue
            if sym in g.non_terminals:
                goto[(i, sym)] = to
            else:
                key = (i, sym)
                entry = ("shift", to)
                if key in action and action[key] != entry:
                    conflicts.append(
                        f"State {i}, symbol '{sym}': shift/reduce conflict -> "
                        f"existing {action[key]} vs new {entry}"
                    )
                action[key] = entry

        for (p_idx, dot, la) in state:
            lhs, rhs = ag.prod(p_idx)
            if dot == len(rhs):
                if p_idx == 0 and la == END_MARKER:
                    key = (i, END_MARKER)
                    entry = ("accept",)
                    if key in action and action[key] != entry:
                        conflicts.append(f"State {i}, '$': conflict {action[key]} vs {entry}")
                    action[key] = entry
                else:
                    key = (i, la)  # reduce only on this item's own lookahead
                    entry = ("reduce", p_idx)
                    if key in action and action[key] != entry:
                        kind = "shift/reduce" if action[key][0] == "shift" else "reduce/reduce"
                        conflicts.append(
                            f"State {i}, symbol '{la}': {kind} conflict -> "
                            f"existing {action[key]} vs new {entry} "
                            f"(production {p_idx}: {lhs} -> {' '.join(rhs) if rhs else EPSILON})"
                        )
                    action[key] = entry

    return LRTableResult(
        ag=ag, states=states, action=action, goto=goto,
        conflicts=conflicts, is_conflict_free=(len(conflicts) == 0)
    )
