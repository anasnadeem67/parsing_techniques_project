"""
slr1_parser.py
--------------
Builds the SLR(1) ACTION/GOTO table. Uses the SAME LR(0) canonical
collection as lr0_parser, but restricts reduce actions to the FOLLOW
set of the production's left-hand side, which resolves many of the
conflicts that plain LR(0) has.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple
from grammar import Grammar, EPSILON, END_MARKER
from lr_common import AugmentedGrammar, augment_grammar, build_lr0_automaton
from first_follow import compute_first_sets, compute_follow_sets
from lr0_parser import LRTableResult


def build_slr1_table(g: Grammar) -> LRTableResult:
    """Same automaton as LR(0); reduce only on terminals in FOLLOW(LHS)."""
    ag = augment_grammar(g)
    states, transitions = build_lr0_automaton(ag)

    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)
    # FOLLOW of augmented start symbol is just {$}
    follow[ag.new_start] = {END_MARKER}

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

        for (p_idx, dot) in state:
            lhs, rhs = ag.prod(p_idx)
            if dot == len(rhs):
                if p_idx == 0:
                    key = (i, END_MARKER)
                    entry = ("accept",)
                    if key in action and action[key] != entry:
                        conflicts.append(f"State {i}, '$': conflict {action[key]} vs {entry}")
                    action[key] = entry
                else:
                    for term in follow[lhs]:  # reduce restricted to FOLLOW(lhs)
                        key = (i, term)
                        entry = ("reduce", p_idx)
                        if key in action and action[key] != entry:
                            kind = "shift/reduce" if action[key][0] == "shift" else "reduce/reduce"
                            conflicts.append(
                                f"State {i}, symbol '{term}': {kind} conflict -> "
                                f"existing {action[key]} vs new {entry} "
                                f"(production {p_idx}: {lhs} -> {' '.join(rhs) if rhs else EPSILON})"
                            )
                        action[key] = entry

    return LRTableResult(
        ag=ag, states=states, action=action, goto=goto,
        conflicts=conflicts, is_conflict_free=(len(conflicts) == 0)
    )
