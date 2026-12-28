# Code anatomy report

Turn a program into a report that someone who has never seen the code can understand: what goes in, what happens, what comes out, and which lines carry the result.

There are two versions. They ask for the same report and work in different ways.

| | Claude skill | Prompts for other assistants |
|---|---|---|
| Folder | [`claude-skill/`](claude-skill/code-anatomy-report) | [`prompts-for-other-llms/`](prompts-for-other-llms) |
| For | Claude with code execution | Copilot, ChatGPT, Gemini and others |
| How it works | Scripts run and measure the program | You send short messages one by one |
| Evidence | Mostly measured | Read or guessed, unless you run the test yourself |
| Result | PDF from LaTeX | Word, PDF or text, whatever the assistant can make |

See a finished one: [`examples/loans-python/code_report.pdf`](examples/loans-python/code_report.pdf), 14 pages about a program of 44 lines.

## What the report contains

1. A sample run with real output: normal, edge and error case
2. Every input with its type, unit, allowed values and effect on the result
3. The algorithm, complete enough to program it again
4. A data-flow graph
5. Three levels: all blocks of the code, the backbone that holds the result, and the single formulas
6. A list of checks, including what was **not** checked

## Version 1: Claude skill

Download [`dist/code-anatomy-report.skill`](dist/code-anatomy-report.skill) and add it to your skills in Claude. For Claude Code, copy the folder instead:

```
cp -r claude-skill/code-anatomy-report ~/.claude/skills/
```

Then ask, for example: *Make a code report for prog.py.*

The scripts also work without Claude. They need Python 3.10 or newer, and for some steps:

| Tool | For |
|---|---|
| R 4 | R programs |
| Graphviz | figures |
| pdfLaTeX with TikZ, tcolorbox and algorithmicx | the PDF |
| pdfplumber, Poppler | checking the PDF |
| LibreOffice with python3-uno | running VBA macros without Excel |
| oletools | reading macros out of `.xlsm` files |

| Script | What it does |
|---|---|
| `trace_python.py` | runs a program and records how data flows, with types and counts |
| `trace_r.R` | the same for R programs, base R only |
| `deletion_test.py` | deletes each statement and runs again: HALTS, CHANGES or REMOVABLE |
| `effects.py` | changes one input at a time and measures the effect |
| `compare_programs.py` | compares two programs on many inputs |
| `brick_usage.py`, `usage_from_flow.py` | count how often each formula is used (Python; any traced language) |
| `vba_static.py`, `vba_run.py` | read VBA macros; run simple ones in LibreOffice |
| `recording_to_flow.py` | reads recorded function calls, for example from Java or R |
| `flow_to_tikz.py`, `level_figures.py`, `csv_to_tex.py`, `make_values.py` | figures, tables and numbers for the report |
| `check_partition.py`, `check_pdf.py` | check the coverage of the code and the finished PDF |

**Warning:** `deletion_test.py` runs *damaged* versions of a program. Removing a check can let a dangerous line run. Use it only on code without effects outside its folder, or with harmless stand-ins.

## Version 2: prompts for other assistants

- [`excel-vba.md`](prompts-for-other-llms/excel-vba.md) for Excel macros
- [`any-language.md`](prompts-for-other-llms/any-language.md) for all other code

Each message is shorter than 2,000 characters, so it fits into small input boxes. Use only an assistant that your company allows for its code, and never paste passwords or real customer data.

If your assistant can run code and accepts long prompts, you can also give it the full standard: [`standard-v4.md`](claude-skill/code-anatomy-report/references/standard-v4.md).

## What has been tested

- **Python:** three small programs. For the example, a separate AI agent rebuilt the program from the pseudocode alone; the output was identical on 300 random files.
- **VBA:** one macro of 43 lines, read and run in LibreOffice 24.2.
- **R:** the full report for one program of 238 lines with invented data (R 4.3). The program itself is not in this repository.
- **Java:** the deletion test on one small program.
- **Prompts:** messages 1, 2, 3 and 5 of the VBA prompt were tried in the free Microsoft 365 Copilot on one public macro. It followed the steps and found real errors. It used the labels too loosely, so their wording was changed afterwards. The new wording has not been tried in Copilot again. The README of the prompts says what to watch. The whole VBA prompt was also tried with a small Claude model.

**Not tested:** messages 4 and 6 to 9 in Copilot, and whether it can make a file; Copilot in a company licence; ChatGPT and Gemini; the prompt for other languages in any of them; Excel itself; reading macros directly from an `.xlsm` file; forms and buttons; programs with several files or more than about 240 lines; Windows and macOS.

## Development

```
python3 tests/run_tests.py        # tests; steps whose tool is missing are skipped and named
python3 tests/build_skill.py      # rebuild dist/ after a change in claude-skill/
sh examples/loans-python/run_all.sh
```

License: [MIT](LICENSE)
