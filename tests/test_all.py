"""Quick sanity tests for all 5 parsing techniques using the classic
expression grammar:  E -> E + T | T   T -> T * F | F   F -> ( E ) | id
"""
import sys
import os

# tests/ is one level below project root; make every module inside
# src/<technique_folder>/ importable regardless of current working directory.
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR = os.path.join(_BASE_DIR, "..", "src")
for _sub in ["00_foundation", "01_ll1", "02_lr0", "03_slr1", "04_clr1", "05_lalr1"]:
    sys.path.insert(0, os.path.join(_SRC_DIR, _sub))

from grammar import parse_grammar
from first_follow import compute_first_sets, compute_follow_sets
from ll1_parser import build_ll1_table, parse_string_ll1
from lr0_parser import build_lr0_table, parse_string_lr
from slr1_parser import build_slr1_table
from clr1_parser import build_clr1_table
from lalr1_parser import build_lalr1_table

GRAMMAR_TEXT = """
E -> E + T | T
T -> T * F | F
F -> ( E ) | id
"""

g = parse_grammar(GRAMMAR_TEXT)
print("=== Grammar ===")
print(g.pretty())
print("Non-terminals:", g.non_terminals)
print("Terminals:", g.terminals)

first = compute_first_sets(g)
follow = compute_follow_sets(g, first)
print("\n=== FIRST ===")
for nt in g.non_terminals:
    print(nt, "=", first[nt])
print("\n=== FOLLOW ===")
for nt in g.non_terminals:
    print(nt, "=", follow[nt])

input_str = "id + id * id".split()

print("\n=== LL(1) ===")
# LL1 grammar must be left-factored / non-left-recursive; this classic grammar
# IS left recursive, so LL1 SHOULD report conflicts (expected & useful for the report)
ll1 = build_ll1_table(g)
print("Is LL(1):", ll1.is_ll1)
print("Conflicts:", ll1.conflicts[:5])

print("\n=== LR(0) ===")
lr0 = build_lr0_table(g)
print("States:", len(lr0.states))
print("Conflict-free:", lr0.is_conflict_free)
print("Conflicts sample:", lr0.conflicts[:3])

print("\n=== SLR(1) ===")
slr1 = build_slr1_table(g)
print("States:", len(slr1.states))
print("Conflict-free:", slr1.is_conflict_free)
ok, trace = parse_string_lr(slr1, input_str)
print("Parse 'id + id * id' accepted:", ok)
for step in trace:
    print(f"  {step.stack:30s} | {step.input_remaining:20s} | {step.action}")

print("\n=== CLR(1) ===")
clr1 = build_clr1_table(g)
print("States:", len(clr1.states))
print("Conflict-free:", clr1.is_conflict_free)
ok2, _ = parse_string_lr(clr1, input_str)
print("Parse accepted:", ok2)

print("\n=== LALR(1) ===")
lalr1 = build_lalr1_table(g)
print("States:", len(lalr1.states))
print("Conflict-free:", lalr1.is_conflict_free)
ok3, _ = parse_string_lr(lalr1, input_str)
print("Parse accepted:", ok3)

# test a rejected string
bad_str = "id + +".split()
ok4, _ = parse_string_lr(slr1, bad_str)
print("\nParse 'id + +' accepted (should be False):", ok4)
