"""
app.py
------
Streamlit UI for "Implementation and Analysis of Parsing Techniques".
Pick a grammar + technique, see FIRST/FOLLOW, the parse table/automaton,
a step-by-step trace, and accept/reject -- or compare all 5 techniques.

Run with:  streamlit run app.py
"""

import sys
import os

# Make modules inside src/<subfolder>/ importable from any cwd.
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR = os.path.join(_BASE_DIR, "src")
for _sub in ["00_foundation", "01_ll1", "02_lr0", "03_slr1", "04_clr1", "05_lalr1"]:
    sys.path.insert(0, os.path.join(_SRC_DIR, _sub))

import streamlit as st
import pandas as pd

from grammar import parse_grammar, GrammarError, EPSILON, END_MARKER
from first_follow import compute_first_sets, compute_follow_sets

from ll1_parser import build_ll1_table, parse_string_ll1
from lr0_parser import build_lr0_table, parse_string_lr
from slr1_parser import build_slr1_table
from clr1_parser import build_clr1_table
from lalr1_parser import build_lalr1_table
from lr_common import item_to_str


st.set_page_config(page_title="Parsing Techniques Lab", layout="wide")

DEFAULT_GRAMMAR = """E -> E + T | T
T -> T * F | F
F -> ( E ) | id"""

DEFAULT_LL1_GRAMMAR = """E -> T Ep
Ep -> + T Ep | eps
T -> F Tp
Tp -> * F Tp | eps
F -> ( E ) | id"""


# ---------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------
st.sidebar.title("⚙️ Configuration")

preset = st.sidebar.selectbox(
    "Quick-load a sample grammar",
    ["(custom)", "Classic expression grammar (left-recursive)", "LL(1)-friendly expression grammar"],
    key="preset_choice",
)

# Only overwrite grammar_text when the preset actually changes, so the
# user can freely edit the box afterwards without it snapping back.
if "last_preset" not in st.session_state:
    st.session_state["last_preset"] = None

if preset != st.session_state["last_preset"]:
    if preset == "Classic expression grammar (left-recursive)":
        st.session_state["grammar_text"] = DEFAULT_GRAMMAR
    elif preset == "LL(1)-friendly expression grammar":
        st.session_state["grammar_text"] = DEFAULT_LL1_GRAMMAR
    else:
        st.session_state["grammar_text"] = ""
    st.session_state["last_preset"] = preset

grammar_text = st.sidebar.text_area(
    "Grammar (one or more lines, '|' for alternatives, 'eps' for ε)",
    height=160,
    key="grammar_text",
)

technique = st.sidebar.selectbox(
    "Parsing technique",
    ["LL(1)", "LR(0)", "SLR(1)", "CLR(1)", "LALR(1)", "Compare All"],
)

input_string = st.sidebar.text_input(
    "Input string to parse (space-separated tokens)",
    value="",
    placeholder="e.g. id + id * id",
    key="input_string",
)

run_clicked = st.sidebar.button("▶ Run", type="primary", use_container_width=True)

st.sidebar.markdown("---")
st.sidebar.caption(
    "Tip: tokens must be space-separated, e.g. `id + id * id` or `( id + id )`. "
    "Use `eps` for an empty production."
)


# ---------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------
st.title("🛠️ Implementation and Analysis of Parsing Techniques")
st.caption("Compiler Construction Project — LL(1), LR(0), SLR(1), CLR(1), LALR(1)")


# ---------------------------------------------------------------------
# Helper render functions
# ---------------------------------------------------------------------
def render_grammar_and_sets(g):
    """Shows the grammar + FIRST/FOLLOW sets (used by every technique view)."""
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("📜 Grammar")
        st.code(g.pretty(), language=None)
        st.write("**Start symbol:**", g.start_symbol)
        st.write("**Non-terminals:**", ", ".join(g.non_terminals))
        st.write("**Terminals:**", ", ".join(g.terminals))

    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)

    with col2:
        st.subheader("🔢 FIRST / FOLLOW Sets")
        rows = []
        for nt in g.non_terminals:
            rows.append({
                "Non-terminal": nt,
                "FIRST": ", ".join(sorted(first[nt])),
                "FOLLOW": ", ".join(sorted(follow[nt])),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    return first, follow


def render_ll1(g):
    """Renders grammar, LL(1) table, conflicts, and parse trace."""
    st.header("LL(1) Predictive Parser")
    first, follow = render_grammar_and_sets(g)

    ll1 = build_ll1_table(g)

    st.subheader("📋 LL(1) Parsing Table")
    # only show terminals that actually got a table entry
    terms_for_table = sorted(set(t for (_, t) in ll1.table.keys()))
    if terms_for_table:
        rows = []
        for nt in g.non_terminals:
            row = {"Non-terminal": nt}
            for t in terms_for_table:
                rhs = ll1.table.get((nt, t))
                row[t] = (f"{nt} -> " + (" ".join(rhs) if rhs else "")) if rhs else ""
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No table entries could be built.")

    if ll1.is_ll1:
        st.success("✅ This grammar IS LL(1) — table has no conflicts.")
    else:
        st.error("❌ This grammar is NOT LL(1) — conflicts found below.")
        for c in ll1.conflicts:
            st.write("•", c)
        st.caption(
            "Common causes: left recursion, or two alternatives that are not left-factored. "
            "Try the LL(1)-friendly sample grammar from the sidebar."
        )

    st.subheader("▶️ Parse Trace")
    tokens = input_string.split()
    if not tokens:
        st.warning("Enter an input string in the sidebar.")
        return
    accepted, trace = parse_string_ll1(g, ll1, tokens)
    trace_df = pd.DataFrame([{"Stack": s.stack, "Remaining Input": s.input_remaining, "Action": s.action} for s in trace])
    st.dataframe(trace_df, use_container_width=True, hide_index=True)
    if accepted:
        st.success(f"✅ ACCEPTED — '{input_string}' is valid according to the grammar.")
    else:
        st.error(f"❌ REJECTED — '{input_string}' is NOT valid according to the grammar.")


def render_lr_family(g, kind: str):
    """Renders states, ACTION/GOTO table, conflicts, and parse trace.
    kind in {LR0, SLR1, CLR1, LALR1}."""
    builders = {
        "LR0": build_lr0_table,
        "SLR1": build_slr1_table,
        "CLR1": build_clr1_table,
        "LALR1": build_lalr1_table,
    }
    titles = {
        "LR0": "LR(0) Parser",
        "SLR1": "SLR(1) Parser",
        "CLR1": "CLR(1) / Canonical LR(1) Parser",
        "LALR1": "LALR(1) Parser",
    }
    st.header(titles[kind])
    render_grammar_and_sets(g)

    table = builders[kind](g)
    ag = table.ag

    st.subheader(f"🧩 Canonical Collection ({len(table.states)} states)")
    with st.expander("Show all states (items)", expanded=False):
        for i, state in enumerate(table.states):
            items_str = "\n".join(sorted(item_to_str(ag, it) for it in state))
            st.markdown(f"**State {i}:**")
            st.code(items_str, language=None)

    st.subheader("📋 ACTION / GOTO Table")
    # shift = "sN", reduce = "rN", accept = "acc"
    terminals_plus_end = list(g.terminals) + [END_MARKER]
    rows = []
    for i in range(len(table.states)):
        row = {"State": f"#{i}"}
        for t in terminals_plus_end:
            entry = table.action.get((i, t))
            if entry is None:
                row[t] = ""
            elif entry[0] == "shift":
                row[t] = f"s{entry[1]}"
            elif entry[0] == "reduce":
                row[t] = f"r{entry[1]}"
            else:
                row[t] = "acc"
        for nt in g.non_terminals:
            to = table.goto.get((i, nt))
            row[nt] = str(to) if to is not None else ""
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.caption("Productions referenced by index (used in reduce actions 'rN'):")
    prod_rows = [{"Prod #": f"#{idx}", "Production": f"{lhs} -> {' '.join(rhs) if rhs else EPSILON}"}
                 for idx, (lhs, rhs) in enumerate(ag.productions)]
    st.dataframe(
        pd.DataFrame(prod_rows),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Prod #": st.column_config.TextColumn("Prod #", width="small"),
            "Production": st.column_config.TextColumn("Production", width="large"),
        },
    )

    if table.is_conflict_free:
        st.success(f"✅ No conflicts — this grammar works under {titles[kind]}.")
    else:
        st.error(f"❌ Conflicts found — this grammar is NOT compatible with {titles[kind]}.")
        for c in table.conflicts:
            st.write("•", c)

    st.subheader("▶️ Parse Trace")
    tokens = input_string.split()
    if not tokens:
        st.warning("Enter an input string in the sidebar.")
        return
    accepted, trace = parse_string_lr(table, tokens)
    trace_df = pd.DataFrame([{"Stack": s.stack, "Remaining Input": s.input_remaining, "Action": s.action} for s in trace])
    st.dataframe(trace_df, use_container_width=True, hide_index=True)
    if accepted:
        st.success(f"✅ ACCEPTED — '{input_string}' is valid according to the grammar.")
    else:
        st.error(f"❌ REJECTED — '{input_string}' is NOT valid according to the grammar.")


def render_comparison(g):
    """Builds all 5 tables and shows a side-by-side comparison + report table."""
    st.header("📊 Comparison of All Five Techniques")
    render_grammar_and_sets(g)

    ll1 = build_ll1_table(g)
    lr0 = build_lr0_table(g)
    slr1 = build_slr1_table(g)
    clr1 = build_clr1_table(g)
    lalr1 = build_lalr1_table(g)

    def verdict_lr(t):
        return "✅ No conflicts" if t.is_conflict_free else f"❌ {len(t.conflicts)} conflict(s)"

    rows = [
        {
            "Technique": "LL(1)",
            "Type": "Top-down",
            "States/Table size": f"{len(ll1.table)} table entries",
            "Conflicts": "✅ No conflicts" if ll1.is_ll1 else f"❌ {len(ll1.conflicts)} conflict(s)",
            "Power (grammar class)": "Weakest — needs non-ambiguous, non-left-recursive, left-factored grammar",
        },
        {
            "Technique": "LR(0)",
            "Type": "Bottom-up",
            "States/Table size": f"{len(lr0.states)} states",
            "Conflicts": verdict_lr(lr0),
            "Power (grammar class)": "Very limited — almost no useful grammar is LR(0)",
        },
        {
            "Technique": "SLR(1)",
            "Type": "Bottom-up",
            "States/Table size": f"{len(slr1.states)} states",
            "Conflicts": verdict_lr(slr1),
            "Power (grammar class)": "Handles more grammars than LR(0), using FOLLOW sets",
        },
        {
            "Technique": "CLR(1)",
            "Type": "Bottom-up",
            "States/Table size": f"{len(clr1.states)} states",
            "Conflicts": verdict_lr(clr1),
            "Power (grammar class)": "Most powerful — handles widest class of grammars, but largest tables",
        },
        {
            "Technique": "LALR(1)",
            "Type": "Bottom-up",
            "States/Table size": f"{len(lalr1.states)} states",
            "Conflicts": verdict_lr(lalr1),
            "Power (grammar class)": "Almost as powerful as CLR(1), with state count close to LR(0)/SLR(1)",
        },
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("▶️ Parsing the same input string with every technique")
    tokens = input_string.split()
    if tokens:
        results = []
        ok_ll1, _ = parse_string_ll1(g, ll1, tokens)
        results.append({"Technique": "LL(1)", "Result": "✅ Accepted" if ok_ll1 else "❌ Rejected"})
        for name, table in [("LR(0)", lr0), ("SLR(1)", slr1), ("CLR(1)", clr1), ("LALR(1)", lalr1)]:
            ok, _ = parse_string_lr(table, tokens)
            results.append({"Technique": name, "Result": "✅ Accepted" if ok else "❌ Rejected"})
        st.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)
    else:
        st.warning("Enter an input string in the sidebar to test parsing.")

    st.subheader("📝 Strengths & Limitations (for your report)")
    st.markdown("""
| Technique | Strengths | Limitations | Practical Use |
|---|---|---|---|
| **LL(1)** | Simple, fast, easy to implement by hand (recursive descent); good error messages | Cannot handle left recursion or ambiguity; requires grammar transformation (left-factoring) | Hand-written parsers, simple config/DSL languages |
| **LR(0)** | Simplest bottom-up method; foundation for the others | Almost no real grammar is conflict-free under LR(0); reduces on every lookahead | Mostly educational, rarely used directly |
| **SLR(1)** | Easy to construct from LR(0) automaton; resolves many LR(0) conflicts using FOLLOW sets | FOLLOW-set based decisions can still over-approximate, causing conflicts SLR(1) can't resolve but LALR(1)/CLR(1) can | Small/teaching parser generators |
| **CLR(1)** | Most precise — every state carries exact lookahead, handles the widest grammar class | State count explodes (can be much larger than LALR/SLR), making tables large and slow to build | Rarely used directly due to table size; theoretical benchmark |
| **LALR(1)** | Nearly as powerful as CLR(1), but with a state count similar to SLR(1)/LR(0) | Can introduce reduce/reduce conflicts when merging states that CLR(1) would have kept separate | Industry standard — used by **yacc/bison**, and many real compilers |
""")


# ---------------------------------------------------------------------
# Main logic
# ---------------------------------------------------------------------
# "last_run" keeps results visible while the user tweaks inputs after
# the first click (Streamlit reruns the script on every interaction).
if run_clicked or "last_run" in st.session_state:
    st.session_state["last_run"] = True

    if not grammar_text.strip():
        st.warning("Please type a grammar in the sidebar (or pick a sample from 'Quick-load a sample grammar').")
        st.stop()

    try:
        g = parse_grammar(grammar_text)
    except GrammarError as e:
        st.error(f"Grammar error: {e}")
        st.stop()

    if technique == "LL(1)":
        render_ll1(g)
    elif technique == "LR(0)":
        render_lr_family(g, "LR0")
    elif technique == "SLR(1)":
        render_lr_family(g, "SLR1")
    elif technique == "CLR(1)":
        render_lr_family(g, "CLR1")
    elif technique == "LALR(1)":
        render_lr_family(g, "LALR1")
    elif technique == "Compare All":
        render_comparison(g)
else:
    st.info(
        "👈 Enter a grammar in the sidebar, choose a parsing technique, "
        "type an input string, then click **Run**."
    )
    st.markdown("""
    ### How to write a grammar
    - One rule per line: `NonTerminal -> alternative1 | alternative2`
    - Separate every token (terminal/non-terminal) with a space.
    - Use `eps` (or `epsilon`, `ε`) to represent an empty production.

    **Example:**
    ```
    E -> E + T | T
    T -> T * F | F
    F -> ( E ) | id
    ```

    ### Notes
    - This sample grammar is **left-recursive**, so it will correctly show
      conflicts under **LL(1)** and **LR(0)** — that's expected and is a
      great example for your report!
    - Switch to the **LL(1)-friendly expression grammar** preset in the
      sidebar to see a conflict-free LL(1) table.
    """)
