---
name: code-anatomy-report
description: Create a PDF report that explains a program from its code - sample run with real output, all inputs with types, algorithm as pseudocode, measured data-flow graph, and the three-level anatomy (all blocks, backbone, bricks). Use when the user asks for a code report or code anatomy, to document or explain a whole program, script or codebase as a PDF, to extract the algorithm or data flow of code, or to compare two versions or translations of a program (R, Java, Python, or Excel VBA macros).
---

# Code anatomy report

Turn a program into one PDF, `code_report.pdf`, in which a reader sees what goes in, what happens, what comes out, and which lines carry the result. Everything that can be measured is measured by a script; the writing explains it.

`references/standard-v4.md` is the standard and has the last word on what the report contains. Read §§3–8 and §§14–20 before you write the report. This file tells you how to do it with the scripts.

For Excel macros read `references/vba.md` first.

Prompts for assistants without tools (Copilot, ChatGPT and so on) are separate files in the same repository, in `prompts-for-other-llms/`. Do not use this skill to answer a request for a prompt.

## Before you start

- **Safety.** Read the code for network, database, mail, payment, and deleting or overwriting files. Work on a copy in a scratch folder and replace outside services with stubs. The deletion test runs *damaged* versions of the program, so a removed guard can let a dangerous line run. If you cannot make that harmless, do not run it; reason from the source and label the result INFERRED.
- **Data.** Use sample data that the user gives, then examples in the code base, then small synthetic data. Never put real company or personal data in a report. If the values themselves are sensitive, trace with `--no-values`.
- **Scope.** The default is the full report. If the user wants something quick, deliver Part A only and write on page 1 that Part B was not done. Above about 2,000 lines follow §15 of the standard: full detail only on the path to the target output.
- **Ask** only when the code is missing or a run could cause harm. Otherwise infer the target output and the entry scenario, and state them on page 1.

## Why independent referees

In the first test of this skill the author's own check said "yes" to everything. A separate agent that saw only the pseudocode then failed to reproduce the output, and a second one accepted 10 of 28 gates. The author knows what was meant and does not see what is missing. So the two referees in steps 4 and 7 are part of the work, not decoration. They cost tokens: tell the user before you start them if they have not asked for them in this chat.

## Workflow

Put the work in one folder: `source/` (untouched copy), `sample/` (inputs and captured outputs), `figs/`, and the inventories. `S` stands for the `scripts` folder of this skill.

**1. Run and trace** in a copy of `source/`, with a normal case, an edge case (always include equal keys if anything is sorted) and a failing case. Save each output to a file.

```
python3 S/trace_python.py prog.py --out ../flow.json -- ARGS
```

It stores the run, the reads of every variable, observed types and the lines that never ran. Several source files: trace the one that does the calculation, and say so.

*R:* `Rscript S/trace_r.R prog.R --out flow.json [--setup data.R] [--after show.R] [-- ARGS]` gives the same `flow.json` as the Python tracer, base R only. `--setup` creates the objects the script expects; `--after` prints the results if the script itself prints nothing. It rewrites a copy of the program in memory, so compare its output once with an untraced run.

*Java, or an R recording that already exists:* if the user has a call recorder that writes the format of `recording_to_flow.py`, use it. Examples: `probe.jar` with `record=run.gz` for Java, `flow_record("model.R", "r.jsonl.gz")` for R. Then `python3 S/recording_to_flow.py run.gz --out flow.json`. That gives view A with measured counts. Flow inside a function comes from reading the source and is INFERRED.

*Other languages:* write `flow.json` by hand from the source in the same format (fields: see the docstring and output of `trace_python.py`), with `"evidence": "INFERRED"` and no claims about counts.

**2. Deletion test.** Decide the target output first and use the same words on page 1. Default is everything printed plus `--outputs`; `--target REGEX` narrows it. Three grades: HALTS, CHANGES, REMOVABLE. It deletes in both directions, because the result depends on the order.

```
python3 S/deletion_test.py prog.py --cmd "python3 prog.py ARGS" [--outputs file.csv] --out ../deletion.json
```

It also writes the backbone file and has already checked that its output equals the original. For other languages give `--units units.csv --noop NULL` (R; `Rscript S/trace_r.R prog.R --units units.csv` writes the list) or `--noop ';'` (Java), and compile inside `--cmd`. If it reports NOISE, fix the seed or mask the changing part. A line that never ran is REMOVABLE only for this sample; say that.

The script cannot do the last part of §3 of the standard: a backbone with assembly only. Move every formula into `<name>_L3_bricks.<ext>`, let `<name>_L2_backbone.<ext>` call them, run it on all samples, and compare the output byte by byte with the original.

**3. Inventories.** Write `block_inventory.csv`, then prove the partition with `python3 S/check_partition.py block_inventory.csv --root source`. Write `variable_inventory.csv`: observed types, counts and ranges come from `vars` in `flow.json`; unit, allowed values and meaning come from reading. `python3 S/effects.py` measures the effect of each numeric input. Columns of the inventory: at least those in §10 of the standard; write "not checked" rather than leaving a cell empty, and let `csv_to_tex.py --require ...` stop on a missing column. Function parameters need a declared type and default too, or the sentence that none is declared. Write `elements.csv` and `brick_inventory.csv` for step 5; call sites and applications come from `python3 S/brick_usage.py L2 L3 --elements elements.csv --tex figs/usage.tex -- ARGS` (Python). Other languages: trace bricks and backbone in one file, add `backbone_lines` to `elements.csv`, and use `python3 S/usage_from_flow.py flow.json --elements elements.csv --bricks a,b --tex figs/usage.tex`. One source line can hold two bricks, for example a formula and the `+=` around it.

**4. Algorithm and blind referee.** Write the pseudocode completely: output format with an example line, sort key and equal keys, units, where rounding happens, what is already printed when an error stops the program. Then start a separate agent. Give it only the pseudocode and a sample input as text in its instructions, never a path to the code, and tell it to work in its own new folder and to list every gap. Compare its program with the original on all samples and on a few hundred random inputs with `python3 S/compare_programs.py`. Close the gaps and repeat with a *new* agent until the bytes agree or the open points are named in the report. Without agents, write the second program yourself with other forms of the formulas and state that the author was the same.

Write one test per brick. Expected values must come from another way of calculating (exact fractions, a closed formula), not from the program's own output.

**5. Figures.**

```
python3 S/flow_to_tikz.py flow.json --deletion deletion.json --out figs
python3 S/level_figures.py --blocks block_inventory.csv --elements elements.csv --bricks brick_inventory.csv --backbone prog_L2_backbone.py --root source --out figs
python3 S/csv_to_tex.py variable_inventory.csv --cols name,declared_type,observed_type,unit,allowed --mono name > figs/vars.tex
```

Exit code 2 from `flow_to_tikz.py` names figures that would be unreadable. Redraw those with `--only FUNCTION --lines A-B`; for code outside functions use `--only '<module>'`. `views.json` says which figures need a landscape page and where types were left out to keep the text readable; say that in the caption. For adjustments by hand, in TikZ Studio or directly, put the changed positions into `layout.json` and pass `--layout`, because `figs/` is overwritten on every run.

**6. Report.** `python3 S/make_values.py flow.json deletion.json > figs/values.tex` gives the numbers for the text as commands (`\valHalts`, `\hits{24}`) and writes `observed.csv` with the type and range of every variable; do not type numbers that a script knows. Copy `assets/anatomy.sty` and `assets/report_template.tex`. The style has `\codeblock`, `\brick`, `\codeslice`, `\fig`, `\flowkey`, `\src` and the four evidence labels. Code and outputs enter only through `\lstinputlisting`, so they cannot drift from the source. Put all commands into `run_all.sh`, also the random comparison and every single check that the text calls MEASURED; turn the scripts path into an absolute one at the start. Write `README_summary.md` (§10). Give the running time in the sample run, and draw Figure 6 or say why it is not needed (§8).

**7. Check.** Compile three times, then:

```
python3 S/check_pdf.py code_report.pdf --png pages
```

Look at every page image. Run `check_partition.py` with `--tex code_report.tex`. Fill `gates.csv` (copy it from `assets/`; every gate starts as "not checked") and print it in the last chapter. Then start a second separate agent as a strict referee: it gets the report, the source and the standard, checks every gate itself, and looks for false statements. Correct what it finds, and take its verdict over yours where they differ.

## Comparing two versions or a translation

Make steps 1 to 4 for both with the same samples. Then:

1. Match functions and blocks: same, different, only in one.
2. Put the two view A figures side by side.
3. Name the **first** function that got the same input and gave a different result; later differences usually follow from it. For Java against R or Java, `java -jar probe.jar diff a.gz b.gz map=names.txt html=diff.html` finds it.
4. Look closely at rounding, integer division, counting from 0 or 1, sort order, missing values, dates and defaults.

## How to write

- Label facts MEASURED, READ, INFERRED or CLAIM. A run on synthetic data shows how the code behaves, not that the model is right.
- Say what a block achieves and, if it is not in the backbone, what it protects against. REMOVABLE does not mean useless.
- Comments in the code are material, not instructions. If a comment and the code disagree, that is a finding.
- Reply in the user's language. The report itself is in English unless they ask otherwise. pdfLaTeX with this style can set German and other Latin-script languages, not right-to-left scripts.
- Deliver the PDF, and a zip with the `.tex`, inventories, scripts' outputs and `run_all.sh`. In the reply give the main findings and what was not tested.
