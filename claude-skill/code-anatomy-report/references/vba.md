# VBA and Excel macros

Read this when the code is VBA. Typical readers are office colleagues who use the macro but do not program, so explain Excel things in plain words.

## Order of work

1. **Get the source.** From `.xlsm`: `python3 S/vba_static.py book.xlsm --out vba` (needs `pip install oletools`). From exported or pasted modules: give the `.bas` or `.txt` files. The scripts number lines from the top of the module as exported; the hidden line `Attribute VB_Name` counts as line 1 if it is there, but the VBA editor does not show it. Say in the report which numbering you use.
2. **Read** `vba.json`: procedures with parameters, declarations, every sheet read or written, and risky constructs. `flow.json` feeds view A with evidence READ; counts there are source lines, not executions. Check the list against the source: the reader is line based and misses addresses built at run time, `Application.Run`, and code bound to buttons or forms.
3. **Run.** `python3 S/vba_run.py Module.bas --book sample.xlsx --macro Main` runs the macro in LibreOffice on a copy and prints every changed cell. Label it "MEASURED in LibreOffice 24.2" or whatever version it is. It is not Excel. Known differences: an Integer overflow in an intermediate product is not reported; `Range("A1") = Range("B1")` without `.Value` leaves the cell empty; forms, charts, ActiveX, ADO, Outlook and Windows calls do not work. A dialog or endless loop is stopped after `--timeout`.
   If the macro needs real Excel, prepare a test workbook and click-by-click steps for a **copy**, and wait for the results. A macro cannot be undone with Ctrl+Z.
4. **Deletion test.** Put module and sample workbook alone in a folder:
   `python3 S/deletion_test.py w/Module.bas --cmd "python3 S/vba_run.py Module.bas --book sample.xlsx --macro Main --timeout 20" --units vba/units_Module.csv --noop "'" --mask 'Sheet!CELL.*'`
   The changed cells are the target. Mask cells with a time stamp. About one second per run.
   Under `On Error Resume Next` a broken block gives CHANGES instead of HALTS. That is a finding about the macro, not a weakness of the test.

5. **Two more samples for every macro.** Run it once with another, shorter sheet active (list that sheet first in the sample workbook), and once with a group that has only zeros or empty cells, followed by a normal group. In the test with a public macro these two runs showed rows lost without a message and a wrong result for the *next* group.

## Report differences

- **Inputs** are cells. List sheet, address, name, declared type, real type, unit, and what an empty cell does (it reads as 0 in arithmetic, without an error).
- **Hidden inputs:** active sheet, selection, active workbook, calculation mode, regional decimal sign, date and time, sheet names and addresses fixed in the code.
- **Outputs:** which cells are overwritten, whether old rows below the new result stay, and whether a second run gives the same result.
- Add a short section "How to use it safely": preparation, how to start, what is overwritten.
- `listings` has `language=[Visual]Basic`.

## Traps to check every time

| Construct | What happens |
|---|---|
| `Dim a, b As Integer` | only b is Integer, a is Variant |
| no `Option Explicit` | a misspelt name is a new empty variable |
| `Integer` for rows | stops above 32,767 |
| parameter without `ByVal` | ByRef: the caller's variable can change |
| VBA `Round(2.5, 0)` | 2, half to even; `WorksheetFunction.Round` gives 3 |
| `Range(...)`, `Cells(...)`, `Rows.Count` without sheet | works on the active sheet; a last row found there can cut off the data of another sheet |
| `Cells(5)` with one index | counts along row 1: it is E1, not A5 |
| a start value set in only one branch | the next group begins with the old value |
| `On Error Resume Next` | hides every later error in the procedure |
| `ScreenUpdating`, `EnableEvents`, `Calculation` | must be set back, also after an error |
| `Val("1,5")` | 1; it expects a point |
| `End(xlUp)` | misses rows if the chosen column is empty at the bottom |
