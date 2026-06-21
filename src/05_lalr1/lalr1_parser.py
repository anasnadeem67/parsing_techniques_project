"""
lalr1_parser.py
---------------
Builds the LALR(1) ACTION/GOTO table by taking the canonical LR(1)
collection and merging states that share the same "core" (the set of
(prod_index, dot_position) pairs, ignoring lookaheads). This keeps the
state count close to LR(0)/SLR(1) while retaining most of CLR(1)'s
lookahead precision.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple, FrozenSet
from grammar import Grammar, EPSILON, END_MARKER
from lr_common import AugmentedGrammar, augment_grammar, build_lr1_automaton
from first_follow import compute_first_sets
from lr0_parser import LRTableResult


def _core(state: FrozenSet[Tuple[int, int, str]]) -> FrozenSet[Tuple[int, int]]:
    """Strips lookaheads, leaving the LR(0) core used to decide which states to merge."""
    return frozenset((p, d) for (p, d, _la) in state)


def build_lalr1_table(g: Grammar) -> LRTableResult:
    """
    Build full LR(1) collection, merge states with the same core, then
    build ACTION/GOTO over the merged states (same rules as CLR(1)).
    Merging can occasionally cause a reduce/reduce conflict that CLR(1)
    wouldn't have had -- the trade-off for fewer states.
    """
    ag = augment_grammar(g)
    first = compute_first_sets(g)
    lr1_states, lr1_transitions = build_lr1_automaton(ag, first)

    # group LR(1) state indices by core
    core_to_group: Dict[FrozenSet[Tuple[int, int]], int] = {}
    state_to_group: Dict[int, int] = {}
    merged_states: List[set] = []  # each entry: merged set of LR1 items

    for idx, state in enumerate(lr1_states):
        core = _core(state)
        if core not in core_to_group:
            core_to_group[core] = len(merged_states)
            merged_states.append(set())
        group = core_to_group[core]
        state_to_group[idx] = group
        merged_states[group] |= set(state)

    merged_states_frozen = [frozenset(s) for s in merged_states]

    # rebuild transitions over merged state indices
    merged_transitions: Dict[Tuple[int, str], int] = {}
    for (frm, sym), to in lr1_transitions.items():
        g_frm = state_to_group[frm]
        g_to = state_to_group[to]
        merged_transitions[(g_frm, sym)] = g_to

    action: Dict[Tuple[int, str], tuple] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    for i, state in enumerate(merged_states_frozen):
        for (frm, sym), to in merged_transitions.items():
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
                    key = (i, la)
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
        ag=ag, states=merged_states_frozen, action=action, goto=goto,
        conflicts=conflicts, is_conflict_free=(len(conflicts) == 0)
    )
