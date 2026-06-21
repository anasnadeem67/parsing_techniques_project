"""
lr0_parser.py
-------------
Builds the LR(0) ACTION/GOTO table from the LR(0) canonical collection
and runs a shift-reduce parse, producing a step-by-step trace.

ACTION table entries are one of:
  ("shift", state)
  ("reduce", prod_index)
  ("accept",)
GOTO table: goto[(state, non_terminal)] = state
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple
from grammar import Grammar, EPSILON, END_MARKER, is_terminal
from lr_common import (
    AugmentedGrammar, augment_grammar, build_lr0_automaton, item_to_str
)


@dataclass
class LRTableResult:
    ag: AugmentedGrammar
    states: list
    action: Dict[Tuple[int, str], tuple]
    goto: Dict[Tuple[int, str], int]
    conflicts: List[str]
    is_conflict_free: bool


def build_lr0_table(g: Grammar) -> LRTableResult:
    """
    Builds ACTION/GOTO from the LR(0) automaton.
    Shift/GOTO come straight from the automaton's transitions.
    Reduce: LR(0) does NOT check lookahead, so a reduce item places
    the reduce action on every terminal + $ -- this is why LR(0)
    conflicts so easily.
    """
    ag = augment_grammar(g)
    states, transitions = build_lr0_automaton(ag)

    action: Dict[Tuple[int, str], tuple] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    for i, state in enumerate(states):
        # shifts / gotos from transitions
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
                        f"State {i}, symbol '{sym}': conflict between {action[key]} and {entry}"
                    )
                action[key] = entry

        # reductions (LR(0) reduces on ANY lookahead -> classic source of conflicts)
        for (p_idx, dot) in state:
            lhs, rhs = ag.prod(p_idx)
            if dot == len(rhs):
                if p_idx == 0:
                    key = (i, END_MARKER)
                    entry = ("accept",)
                else:
                    # LR(0): reduce action placed on every terminal + $ (no lookahead check)
                    for term in list(g.terminals) + [END_MARKER]:
                        key = (i, term)
                        entry = ("reduce", p_idx)
                        if key in action and action[key] != entry:
                            conflicts.append(
                                f"State {i}, symbol '{term}': conflict between "
                                f"{action[key]} and {entry} (production {p_idx}: "
                                f"{lhs} -> {' '.join(rhs) if rhs else EPSILON})"
                            )
                        action[key] = entry
                    continue
                if key in action and action[key] != entry:
                    conflicts.append(
                        f"State {i}, symbol '$': conflict between {action[key]} and {entry}"
                    )
                action[key] = entry

    return LRTableResult(
        ag=ag, states=states, action=action, goto=goto,
        conflicts=conflicts, is_conflict_free=(len(conflicts) == 0)
    )


@dataclass
class ParseStep:
    stack: str
    input_remaining: str
    action: str


def parse_string_lr(table: LRTableResult, input_tokens: List[str]) -> Tuple[bool, List[ParseStep]]:
    """
    Generic shift-reduce driver, works for LR0 / SLR1 / CLR1 / LALR1 tables.
    Keeps a state stack and a symbol stack in parallel, driven purely
    by ACTION[state, current_token]: shift pushes, reduce pops |RHS|
    then follows GOTO, accept ends the parse.
    """
    tokens = input_tokens + [END_MARKER]
    stack = [0]
    symbol_stack: List[str] = []
    pos = 0
    trace: List[ParseStep] = []
    ag = table.ag

    while True:
        state = stack[-1]
        cur = tokens[pos]
        remaining = " ".join(tokens[pos:])
        # interleave state/symbol stacks for a readable trace, e.g. "0 E 1 + 8"
        stack_repr = " ".join(str(x) for x in
                               sum([[symbol_stack[i], str(stack[i + 1])] for i in range(len(symbol_stack))], [str(stack[0])]))

        key = (state, cur)
        if key not in table.action:
            trace.append(ParseStep(stack_repr, remaining, f"ERROR: no action for state {state}, symbol '{cur}'"))
            return False, trace

        entry = table.action[key]

        if entry[0] == "shift":
            trace.append(ParseStep(stack_repr, remaining, f"shift to state {entry[1]}"))
            symbol_stack.append(cur)
            stack.append(entry[1])
            pos += 1
        elif entry[0] == "reduce":
            p_idx = entry[1]
            lhs, rhs = ag.prod(p_idx)
            rhs_str = " ".join(rhs) if rhs else EPSILON
            trace.append(ParseStep(stack_repr, remaining, f"reduce by {lhs} -> {rhs_str}"))
            pop_n = len(rhs)
            for _ in range(pop_n):
                stack.pop()
                symbol_stack.pop()
            top_state = stack[-1]
            goto_key = (top_state, lhs)
            if goto_key not in table.goto:
                trace.append(ParseStep(stack_repr, remaining, f"ERROR: no GOTO for state {top_state}, '{lhs}'"))
                return False, trace
            new_state = table.goto[goto_key]
            symbol_stack.append(lhs)
            stack.append(new_state)
        elif entry[0] == "accept":
            trace.append(ParseStep(stack_repr, remaining, "ACCEPT"))
            return True, trace
