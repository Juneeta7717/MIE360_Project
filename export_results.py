"""Export simulation runs to an Excel workbook for comparing runs.

Usage in the notebook (after run_replications):
    from export_results import export_runs
    runs = {
        "A": dict(warm_up_days=0,   run_days=500,  replications=20, seeds="seed(replication)", notes="no warm-up",
                  results=(wait_list, queue_length_list, utilization_list, wait_9_12_list, onco_over_5_hours_list)),
        "B": dict(...),
    }
    export_runs(runs, bed_capacity, ward_specialties, "run_comparison.xlsx")
`results` is exactly what run_replications returns. Every list holds one value per replication.
"""
import math
from statistics import mean, stdev
from scipy import stats
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="F3F3F3")


def mean_hw(values):
    """Mean and 95% t half-width across replications."""
    n = len(values)
    hw = stats.t.ppf(0.975, n - 1) * stdev(values) / math.sqrt(n) if n > 1 else float("nan")
    return mean(values), hw


def _header(ws, row, labels):
    for c, text in enumerate(labels, 1):
        cell = ws.cell(row=row, column=c, value=text)
        cell.fill, cell.font = HEADER_FILL, Font(bold=True)


def _fmt(ws, cols, rows, pattern):
    for col in cols:
        for r in rows:
            ws[f"{col}{r}"].number_format = pattern


def export_runs(runs, bed_capacity, ward_specialties, path):
    labels = list(runs)
    wb = Workbook()
    cw, c9, st, wr, w9 = wb.active, wb.create_sheet("Compare 9-12"), wb.create_sheet("Settings"), wb.create_sheet("Ward results"), wb.create_sheet("9-12 wait")
    cw.title = "Compare wards"

    # Settings: one row per run
    _header(st, 1, ["Run", "Warm-up (days)", "Run length after warm-up (days)", "Replications", "Seeds", "What changed / notes"])
    for i, (lab, r) in enumerate(runs.items(), 2):
        st.append([lab, r["warm_up_days"], r["run_days"], r["replications"], r.get("seeds", ""), r.get("notes", "")])

    # Ward results: one row per run and ward
    _header(wr, 1, ["Run", "Ward", "Specialty", "Beds", "Avg wait (h)", "Wait ± (h)", "Wait ± %", "Utilization", "Util ±", "Util ± %",
                    "Avg queue length", "Queue ±", "Queue ± %"])
    row = 2
    for lab, r in runs.items():
        wait, queue, util = r["results"][0], r["results"][1], r["results"][2]
        for k in range(len(bed_capacity)):
            (w, wh), (u, uh), (q, qh) = mean_hw(wait[k]), mean_hw(util[k]), mean_hw(queue[k])
            wr.append([lab, k + 1, ward_specialties[k], bed_capacity[k], w, wh, f"=F{row}/E{row}", u, uh, f"=I{row}/H{row}", q, qh, f"=L{row}/K{row}"])
            row += 1
    n_wr = row - 1
    _fmt(wr, "EFKL", range(2, n_wr + 1), "0.00"); _fmt(wr, "HI", range(2, n_wr + 1), "0.000"); _fmt(wr, "GJM", range(2, n_wr + 1), "0.0%")

    # 9-12 wait: per specialty (+ Onco fraction over 5 h)
    _header(w9, 1, ["Run", "Specialty", "Mean (h)", "± (h)", "± %"])
    row = 2
    spec_order = []
    for lab, r in runs.items():
        wait912, onco = r["results"][3], r["results"][4]
        for s, vals in wait912.items():
            m, h = mean_hw(vals); w9.append([lab, s, m, h, f"=D{row}/C{row}"]); row += 1
            if s not in spec_order: spec_order.append(s)
        m, h = mean_hw(onco); w9.append([lab, "Onco >5 h (fraction)", m, h, f"=D{row}/C{row}"]); row += 1
    spec_order.append("Onco >5 h (fraction)")
    n_w9 = row - 1
    _fmt(w9, "CD", range(2, n_w9 + 1), "0.00"); _fmt(w9, "E", range(2, n_w9 + 1), "0.0%")

    # Compare wards: run labels in B1/B2, change them to compare other runs
    cw["A1"], cw["B1"], cw["A2"], cw["B2"] = "Run A", labels[0], "Run B", labels[-1]
    _header(cw, 4, ["Ward", "Specialty", "Wait run A (h)", "Wait run B (h)", "Wait diff (B-A)", "Wait diff %", "Wait differs?",
                    "Util run A", "Util run B", "Util diff (B-A)", "Util differs?"])
    W = "'Ward results'!"
    sif = lambda col, run, r: f"SUMIFS({W}${col}:${col},{W}$A:$A,{run},{W}$B:$B,$A{r})"
    for k in range(len(bed_capacity)):
        r = 5 + k
        cw.append([k + 1, ward_specialties[k], "=" + sif("E", "$B$1", r), "=" + sif("E", "$B$2", r), f"=D{r}-C{r}", f'=IF(C{r}=0,"",E{r}/C{r})',
                   f'=IF(ABS(E{r})>{sif("F", "$B$1", r)}+{sif("F", "$B$2", r)},"Yes","No")',
                   "=" + sif("H", "$B$1", r), "=" + sif("H", "$B$2", r), f"=I{r}-H{r}",
                   f'=IF(ABS(J{r})>{sif("I", "$B$1", r)}+{sif("I", "$B$2", r)},"Yes","No")'])
    last = 4 + len(bed_capacity)
    _fmt(cw, "CDE", range(5, last + 1), "0.00"); _fmt(cw, "F", range(5, last + 1), "0.0%"); _fmt(cw, "HIJ", range(5, last + 1), "0.000")
    cw.freeze_panes = "A5"

    # Compare 9-12
    c9["A1"], c9["B1"], c9["A2"], c9["B2"] = "Run A", "='Compare wards'!B1", "Run B", "='Compare wards'!B2"
    _header(c9, 4, ["Specialty", "Run A mean (h)", "Run B mean (h)", "Diff (B-A)", "Diff %", "Differs?"])
    S = "'9-12 wait'!"
    cnt = lambda run, r: f"COUNTIFS({S}$A:$A,{run},{S}$B:$B,$A{r})"
    sm = lambda col, run, r: f"SUMIFS({S}${col}:${col},{S}$A:$A,{run},{S}$B:$B,$A{r})"
    for i, s in enumerate(spec_order):
        r = 5 + i
        c9.append([s, f'=IF({cnt("$B$1", r)}=0,"",{sm("C", "$B$1", r)})', f'=IF({cnt("$B$2", r)}=0,"",{sm("C", "$B$2", r)})',
                   f'=IF(OR(B{r}="",C{r}=""),"",C{r}-B{r})', f'=IF(D{r}="","",D{r}/B{r})',
                   f'=IF(D{r}="","",IF(ABS(D{r})>{sm("D", "$B$1", r)}+{sm("D", "$B$2", r)},"Yes","No"))'])
    _fmt(c9, "BCD", range(5, 5 + len(spec_order)), "0.00"); _fmt(c9, "E", range(5, 5 + len(spec_order)), "0.0%")
    c9.freeze_panes = "A5"

    for ws in wb.worksheets:
        for col in range(1, ws.max_column + 1):
            ws.column_dimensions[get_column_letter(col)].width = 16
    wb.save(path)
    return path
