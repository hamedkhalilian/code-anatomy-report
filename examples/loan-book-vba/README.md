# VBA example

`LoanBook.bas` is a small macro with typical traps: `Dim r, lastRow As Integer`, no `Option Explicit`, `ActiveSheet`, `On Error Resume Next`. `loans.xlsx` holds invented data.

```
S=../../claude-skill/code-anatomy-report/scripts
python3 $S/vba_static.py LoanBook.bas --out vba
python3 $S/vba_run.py LoanBook.bas --book loans.xlsx --macro PriceBook
```

The second command needs LibreOffice. It prints every cell that the macro changed and leaves `loans.xlsx` as it is.
