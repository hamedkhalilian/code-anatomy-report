Attribute VB_Name = "LoanBook"
Const FEE = 0.01

Public Sub PriceBook()
    Dim ws As Worksheet
    Dim r, lastRow As Integer
    Dim total As Double
    Set ws = Worksheets("Loans")
    market = Worksheets("Settings").Range("B1").Value
    lastRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row
    For r = 2 To lastRow
        If ws.Cells(r, 4).Value <= 0 Then
            ws.Cells(r, 5).Value = "bad term"
        Else
            ws.Cells(r, 5).Value = Annuity(ws.Cells(r, 2).Value, ws.Cells(r, 3).Value, ws.Cells(r, 4).Value)
            ws.Cells(r, 6).Value = Round(PresentValue(ws.Cells(r, 5).Value, ws.Cells(r, 4).Value, market) * (1 - FEE), 2)
            total = total + ws.Cells(r, 6).Value
        End If
    Next r
    WriteTotal total
End Sub

Function Annuity(principal, rate, years) As Double
    If rate = 0 Then
        Annuity = principal / years
    Else
        Annuity = principal * rate / (1 - (1 + rate) ^ _
            -years)
    End If
End Function

Function PresentValue(payment, years, market) As Double
    Dim t As Integer
    For t = 1 To years
        PresentValue = PresentValue + payment / (1 + market) ^ t
    Next t
End Function

Private Sub WriteTotal(total As Double)
    On Error Resume Next
    ActiveSheet.Range("H1").Value = total
    Worksheets("Settings").Range("B2").Value = Now ' last run
End Sub
