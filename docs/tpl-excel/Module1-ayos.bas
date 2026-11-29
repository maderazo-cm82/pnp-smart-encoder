Attribute VB_Name = "Module1"
' TPL - PRIMADZ: inayos na Save / Modify / Reset (2026-11-29)
' - Sine-save na rin ang Inception Date, Premium, Verification Code at Policy Type (Record AH:AK),
'   para tama ang reprint kapag Modify.
' - Ibinabalik ng Modify ang orihinal na petsa (C4); ibinabalik ng Reset ang =TODAY().
' - Binubura ng Reset ang D1/E1, para hindi mapatungan ang lumang record kapag hindi itinuloy ang Modify.
' - Hindi magse-save kapag walang pangalan o kapag mali ang premium.

Sub Reset()
    With Sheets("TPL Form")
        .Range("E4,C5,E5,E6,C7,E7,C8,E8,C9,E9,C10,E10,C11,E11,C12").Value = ""
        .Range("C4").Formula = "=TODAY()"
        .Range("D1").Value = ""
        .Range("E1").Value = ""
    End With
End Sub

Sub Save()
    Dim frm As Worksheet
    Dim database As Worksheet
    Dim iRow As Long
    Dim iSerial As Long

    Set frm = ThisWorkbook.Sheets("TPL Form")
    Set database = ThisWorkbook.Sheets("Record")

    If Trim(frm.Range("C10").Value) = "" Then
        MsgBox "Walang Client Name.", vbOKOnly + vbExclamation, "SAVE"
        End
    End If
    If IsError(Sheets("OR-Print").Range("D12").Value) Or Sheets("OR-Print").Range("D12").Value = "" Then
        MsgBox "Walang breakdown ang premium na ito sa OR-Print. Pumili ng premium sa listahan.", vbOKOnly + vbExclamation, "SAVE"
        End
    End If

    If database.Range("AH2").Value = "" Then
        database.Range("AH2").Value = "INCEPTION DATE"
        database.Range("AI2").Value = "PREMIUM"
        database.Range("AJ2").Value = "VERIFICATION CODE"
        database.Range("AK2").Value = "POLICY TYPE"
    End If

    If Trim(frm.Range("E1").Value) = "" Then
        iRow = database.Range("A" & Application.Rows.Count).End(xlUp).Row + 1
        If iRow <= 3 Or Not IsNumeric(database.Cells(iRow - 1, 1).Value) Then
            iSerial = Application.WorksheetFunction.Max(database.Range("A:A")) + 1
        Else
            iSerial = database.Cells(iRow - 1, 1).Value + 1
        End If
    Else
        iRow = frm.Range("D1").Value
        iSerial = frm.Range("E1").Value
    End If

    With database
        .Cells(iRow, 1).Value = iSerial
        .Cells(iRow, 2).Value = frm.Range("C4").Value
        .Cells(iRow, 3).Value = frm.Range("C7").Value
        .Cells(iRow, 4).Value = frm.Range("C8").Value
        .Cells(iRow, 5).Value = frm.Range("C9").Value
        .Cells(iRow, 6).Value = frm.Range("C10").Value
        .Cells(iRow, 7).Value = frm.Range("C11").Value
        .Cells(iRow, 8).Value = frm.Range("E4").Value
        .Cells(iRow, 9).Value = frm.Range("E5").Value
        .Cells(iRow, 10).Value = frm.Range("E6").Value
        .Cells(iRow, 11).Value = frm.Range("E7").Value
        .Cells(iRow, 12).Value = frm.Range("E8").Value
        .Cells(iRow, 13).Value = frm.Range("E9").Value
        .Cells(iRow, 14).Value = frm.Range("E10").Value
        .Cells(iRow, 34).Value = frm.Range("C12").Value   ' AH Inception Date
        .Cells(iRow, 35).Value = frm.Range("C6").Value    ' AI Premium
        .Cells(iRow, 36).Value = frm.Range("E11").Value   ' AJ Verification Code
        .Cells(iRow, 37).Value = frm.Range("C5").Value    ' AK Policy Type
    End With

    frm.Range("D1").Value = ""
    frm.Range("E1").Value = ""
End Sub

Sub Modify()
    Dim iRow As Long
    Dim iSerial As Long
    Dim frm As Worksheet
    Dim rec As Worksheet

    Set frm = Sheets("TPL Form")
    Set rec = Sheets("Record")

    iSerial = Application.InputBox("Please enter Serial Number to make Modification.", "Modify", , , , , , 1)
    If iSerial = 0 Then Exit Sub

    On Error Resume Next
    iRow = Application.WorksheetFunction.IfError( _
        Application.WorksheetFunction.Match(iSerial, rec.Range("A:A"), 0), 0)
    On Error GoTo 0

    If iRow = 0 Then
        MsgBox "No Record Found.", vbOKOnly + vbCritical, "No Record"
        Exit Sub
    End If

    frm.Range("D1").Value = iRow
    frm.Range("E1").Value = iSerial

    frm.Range("C4").Value = rec.Cells(iRow, 2).Value
    frm.Range("C7").Value = rec.Cells(iRow, 3).Value
    frm.Range("C8").Value = rec.Cells(iRow, 4).Value
    frm.Range("C9").Value = rec.Cells(iRow, 5).Value
    frm.Range("C10").Value = rec.Cells(iRow, 6).Value
    frm.Range("C11").Value = rec.Cells(iRow, 7).Value
    frm.Range("E4").Value = rec.Cells(iRow, 8).Value
    frm.Range("E5").Value = rec.Cells(iRow, 9).Value
    frm.Range("E6").Value = rec.Cells(iRow, 10).Value
    frm.Range("E7").Value = rec.Cells(iRow, 11).Value
    frm.Range("E8").Value = rec.Cells(iRow, 12).Value
    frm.Range("E9").Value = rec.Cells(iRow, 13).Value
    frm.Range("E10").Value = rec.Cells(iRow, 14).Value
    If rec.Cells(iRow, 34).Value <> "" Then frm.Range("C12").Value = rec.Cells(iRow, 34).Value
    If rec.Cells(iRow, 35).Value <> "" Then frm.Range("C6").Value = rec.Cells(iRow, 35).Value
    If rec.Cells(iRow, 36).Value <> "" Then frm.Range("E11").Value = rec.Cells(iRow, 36).Value
    If rec.Cells(iRow, 37).Value <> "" Then frm.Range("C5").Value = rec.Cells(iRow, 37).Value
End Sub
