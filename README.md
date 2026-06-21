# Implementation and Analysis of Parsing Techniques

A grammar parsing tool covering LL(1), LR(0), SLR(1), CLR(1), and LALR(1).
The application takes a context-free grammar and an input string, builds
the parsing table/automaton for the selected technique, and checks whether
the string is accepted.

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Project structure

```
parsing_techniques_project/
├── app.py
├── requirements.txt
├── Report
├── src/
│   ├── 00_foundation/
│   │   ├── grammar.py
│   │   ├── first_follow.py
│   │   └── lr_common.py
│   ├── 01_ll1/
│   │   └── ll1_parser.py
│   ├── 02_lr0/
│   │   └── lr0_parser.py
│   ├── 03_slr1/
│   │   └── slr1_parser.py
│   ├── 04_clr1/
│   │   └── clr1_parser.py
│   └── 05_lalr1/
│       └── lalr1_parser.py
└── tests/
    └── test_all.py
```

## Grammar input format

```
E -> E + T | T
T -> T * F | F
F -> ( E ) | id
```

- One non-terminal per line, alternatives separated by `|`.
- Tokens must be space-separated.
- `eps` (or `epsilon`, `ε`) represents an empty production.

## Running tests without the UI

```bash
python3 tests/test_all.py
```
