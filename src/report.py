"""openpyxl 기반 엑셀 보고서 빌더 (네이티브 표/차트/조건부서식)."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.chart import BarChart, RadarChart, ScatterChart, PieChart, LineChart, Reference, Series
from openpyxl.chart.marker import Marker
from openpyxl.worksheet.table import Table, TableStyleInfo

NAVY = "1F3864"
LIGHT_BLUE = "D9E2F3"
GRAY = "F2F2F2"
CLUSTER_COLORS = ["4472C4", "ED7D31", "70AD47", "FFC000", "7030A0"]

THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _title(ws, text, cell="A1", span=6, size=16):
    ws.merge_cells(f"{cell}:{get_column_letter(span)}{cell[1:]}")
    c = ws[cell]
    c.value = text
    c.font = Font(size=size, bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=NAVY)
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[int(cell[1:])].height = size * 1.8


def _subtitle(ws, text, row, span=6):
    ws.merge_cells(f"A{row}:{get_column_letter(span)}{row}")
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(size=10, italic=True, color="595959")


def _section_header(ws, text, row, span=6):
    ws.merge_cells(f"A{row}:{get_column_letter(span)}{row}")
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(size=12, bold=True, color=NAVY)
    c.fill = PatternFill("solid", fgColor=LIGHT_BLUE)


def style_header_row(ws, row, n_cols, start_col=1):
    for i in range(n_cols):
        c = ws.cell(row=row, column=start_col + i)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER


def autosize_columns(ws, min_width=10, max_width=40):
    widths = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None or isinstance(cell, type(ws["A1"])) is False:
                pass
            if cell.value is not None:
                col = cell.column_letter
                length = len(str(cell.value))
                widths[col] = max(widths.get(col, 0), length)
    for col, width in widths.items():
        ws.column_dimensions[col].width = min(max(width + 2, min_width), max_width)


def _write_table(ws, start_row, start_col, headers, rows, number_format="0.0"):
    """헤더 + 데이터 행을 써 넣고 (끝행, 끝열) 좌표를 반환."""
    for j, h in enumerate(headers):
        ws.cell(row=start_row, column=start_col + j, value=h)
    style_header_row(ws, start_row, len(headers), start_col)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            cell = ws.cell(row=start_row + 1 + i, column=start_col + j, value=v)
            cell.border = BORDER
            if isinstance(v, float):
                cell.number_format = number_format
    end_row = start_row + len(rows)
    end_col = start_col + len(headers) - 1
    return end_row, end_col


def build_overview_sheet(wb, ctx):
    ws = wb.active
    ws.title = "개요"
    ws.sheet_view.showGridLines = False

    _title(ws, "GA지사 1그룹 성과지표 클러스터링 분석 보고서", "A1", span=7)
    _subtitle(
        ws,
        f"분석 대상: 그룹분류=1그룹 {ctx['n_total']}개 지사  |  분석 방법: 이상치 윈저라이즈(1~99%) + RobustScaler + KMeans(k={ctx['k']}, 실루엣 {ctx['silhouette']:.3f})  |  산출일: {ctx['run_date']}",
        row=2,
        span=7,
    )

    row = 4
    _section_header(ws, "1. 방법론 요약", row, span=7)
    row += 1
    for line in ctx["methodology_lines"]:
        ws.cell(row=row, column=1, value=f"· {line}")
        ws.merge_cells(f"A{row}:G{row}")
        row += 1

    row += 1
    _section_header(ws, "2. k(클러스터 수) 선택 근거", row, span=7)
    row += 1
    score_df = ctx["score_df"]
    headers = ["k", "inertia", "silhouette"]
    rows = [(int(r.k), float(r.inertia), float(r.silhouette)) for r in score_df.itertuples()]
    end_row, end_col = _write_table(ws, row, 1, headers, rows, number_format="0.000")
    table_top = row

    chart = LineChart()
    chart.title = "k별 실루엣 점수 / inertia"
    chart.style = 2
    chart.y_axis.title = "silhouette"
    chart.x_axis.title = "k"
    cats = Reference(ws, min_col=1, min_row=table_top + 1, max_row=end_row)
    sil_ref = Reference(ws, min_col=3, min_row=table_top, max_row=end_row)
    chart.add_data(sil_ref, titles_from_data=True)
    chart.set_categories(cats)
    chart.height = 7
    chart.width = 14
    ws.add_chart(chart, f"E{table_top}")

    row = end_row + 10
    _section_header(ws, "3. 클러스터 요약", row, span=7)
    row += 1
    summary_headers = ["클러스터", "라벨", "N", "비중(%)", "핵심 특징"]
    summary_rows = [
        (c, ctx["labels"][c]["title"], int(ctx["sizes"].loc[c, "N"]), float(ctx["sizes"].loc[c, "비중(%)"]), ctx["labels"][c]["oneliner"])
        for c in ctx["cluster_order"]
    ]
    end_row2, _ = _write_table(ws, row, 1, summary_headers, summary_rows, number_format="0.0")
    pie_top = row

    pie = PieChart()
    pie.title = "클러스터 크기 분포"
    data = Reference(ws, min_col=3, min_row=pie_top, max_row=end_row2)
    cats = Reference(ws, min_col=1, min_row=pie_top + 1, max_row=end_row2)
    pie.add_data(data, titles_from_data=True)
    pie.set_categories(cats)
    pie.height = 7
    pie.width = 10
    ws.add_chart(pie, f"G{pie_top}")

    row = end_row2 + 3
    _section_header(ws, "4. 핵심 Findings", row, span=7)
    row += 1
    for line in ctx["findings"]:
        ws.cell(row=row, column=1, value=f"· {line}")
        ws.merge_cells(f"A{row}:G{row}")
        ws.row_dimensions[row].height = 28
        ws.cell(row=row, column=1).alignment = Alignment(wrap_text=True, vertical="top")
        row += 1

    autosize_columns(ws)
    ws.column_dimensions["A"].width = 14
    return ws


def build_profile_sheet(wb, ctx):
    ws = wb.create_sheet("그룹별_핵심지표")
    ws.sheet_view.showGridLines = False
    metric_cols = ctx["metric_cols"]
    profile = ctx["profile"]  # rows: cluster idx... + '전체평균'
    sizes = ctx["sizes"]

    headers = ["구분", "N", "비중(%)"] + metric_cols
    rows = []
    for idx in profile.index:
        if idx == "전체평균":
            rows.append(("전체평균", ctx["n_total"], 100.0, *[float(profile.loc[idx, m]) for m in metric_cols]))
        else:
            rows.append(
                (
                    f"클러스터{idx} ({ctx['labels'][idx]['title']})",
                    int(sizes.loc[idx, "N"]),
                    float(sizes.loc[idx, "비중(%)"]),
                    *[float(profile.loc[idx, m]) for m in metric_cols],
                )
            )
    end_row, end_col = _write_table(ws, 2, 1, headers, rows, number_format="0.0")

    # 전체평균 행은 회색으로 구분(조건부서식 대상에서 제외)
    total_row_excel = 2 + len(rows)
    for col in range(1, end_col + 1):
        ws.cell(row=total_row_excel, column=col).fill = PatternFill("solid", fgColor=GRAY)
        ws.cell(row=total_row_excel, column=col).font = Font(italic=True)

    cluster_first_row = 3
    cluster_last_row = total_row_excel - 1
    lower_better = {c for c, d in ctx["direction"].items() if d == -1}
    for j, m in enumerate(metric_cols):
        col_idx = 4 + j
        col_letter = get_column_letter(col_idx)
        rng = f"{col_letter}{cluster_first_row}:{col_letter}{cluster_last_row}"
        if m in lower_better:
            rule = ColorScaleRule(
                start_type="min", start_color="C6E0B4",
                mid_type="percentile", mid_value=50, mid_color="FFEB9C",
                end_type="max", end_color="F8696B",
            )
        else:
            rule = ColorScaleRule(
                start_type="min", start_color="F8696B",
                mid_type="percentile", mid_value=50, mid_color="FFEB9C",
                end_type="max", end_color="C6E0B4",
            )
        ws.conditional_formatting.add(rng, rule)

    ws.freeze_panes = "A3"
    note_row = total_row_excel + 2
    ws.cell(row=note_row, column=1, value="※ 색상: 녹색=해당 지표 기준 상대적으로 우수, 적색=상대적으로 저조 (손해율은 낮을수록 우수하도록 색상 스케일을 반전 적용함)")
    ws.merge_cells(f"A{note_row}:{get_column_letter(end_col)}{note_row}")
    ws.cell(row=note_row, column=1).font = Font(italic=True, size=9, color="595959")

    autosize_columns(ws)
    ws.column_dimensions["A"].width = 26
    return ws


def build_chart_sheet(wb, ctx):
    ws = wb.create_sheet("시각화")
    ws.sheet_view.showGridLines = False
    metric_cols = ctx["metric_cols"]
    oriented_z = ctx["oriented_z"]
    profile = ctx["profile"]

    # --- 1) 레이더 차트용 데이터: 우수도 z-score ---
    ws.cell(row=1, column=1, value="[클러스터별 우수도 z-score 프로파일]")
    headers = ["지표"] + [f"클러스터{c}" for c in ctx["cluster_order"]]
    rows = []
    for m in metric_cols:
        rows.append((m, *[float(oriented_z.loc[c, m]) for c in ctx["cluster_order"]]))
    end_row, end_col = _write_table(ws, 2, 1, headers, rows, number_format="0.00")

    radar = RadarChart()
    radar.type = "filled"
    radar.title = "클러스터별 성과지표 우수도 프로파일 (z-score)"
    cats = Reference(ws, min_col=1, min_row=3, max_row=end_row)
    data = Reference(ws, min_col=2, max_col=end_col, min_row=2, max_row=end_row)
    radar.add_data(data, titles_from_data=True)
    radar.set_categories(cats)
    radar.height = 12
    radar.width = 18
    for i, series in enumerate(radar.series):
        series.graphicalProperties.line.solidFill = CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
        series.graphicalProperties.solidFill = CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
        series.graphicalProperties.solidFill.alpha = 30
    ws.add_chart(radar, "H2")

    # --- 2) 원 단위 그룹별 막대차트: 생산성 / 유지율 / 손해율 ---
    groups = ctx["metric_groups"]
    start_row = end_row + 3
    chart_anchor_row = start_row
    for gname, cols in groups.items():
        ws.cell(row=start_row, column=1, value=f"[{gname} 지표 - 클러스터별 평균(원 단위)]")
        headers = ["클러스터"] + cols
        rows = []
        for c in ctx["cluster_order"]:
            rows.append((f"클러스터{c}", *[float(profile.loc[c, m]) for m in cols]))
        rows.append(("전체평균", *[float(profile.loc["전체평균", m]) for m in cols]))
        er, ec = _write_table(ws, start_row + 1, 1, headers, rows, number_format="0.0")

        bar = BarChart()
        bar.type = "col"
        bar.grouping = "clustered"
        bar.title = f"{gname} 지표 비교"
        cats = Reference(ws, min_col=1, min_row=start_row + 2, max_row=er)
        data = Reference(ws, min_col=2, max_col=ec, min_row=start_row + 1, max_row=er)
        bar.add_data(data, titles_from_data=True)
        bar.set_categories(cats)
        bar.height = 8
        bar.width = 14
        ws.add_chart(bar, f"H{chart_anchor_row + 24}")
        chart_anchor_row += 17
        start_row = er + 3

    # --- 3) PCA 산점도 (시각화 전용, 군집 분리도 참고) ---
    ws.cell(row=start_row, column=1, value=f"[PCA 2차원 투영 - 참고용 (PC1 설명력 {ctx['pca_var'][0]*100:.1f}%, PC2 {ctx['pca_var'][1]*100:.1f}%)]")
    start_row += 1
    pca_df = ctx["pca_df"].sort_values("클러스터").reset_index(drop=True)
    headers = ["PC1", "PC2"]
    er, ec = _write_table(ws, start_row, 1, headers, list(pca_df[["PC1", "PC2"]].itertuples(index=False, name=None)), number_format="0.00")

    scatter = ScatterChart()
    scatter.title = "PCA 산점도 (클러스터별 색상)"
    scatter.x_axis.title = f"PC1 ({ctx['pca_var'][0]*100:.1f}%)"
    scatter.y_axis.title = f"PC2 ({ctx['pca_var'][1]*100:.1f}%)"
    scatter.height = 12
    scatter.width = 18

    row_cursor = start_row + 1
    for i, c in enumerate(ctx["cluster_order"]):
        n = int((pca_df["클러스터"] == c).sum())
        x_ref = Reference(ws, min_col=1, min_row=row_cursor, max_row=row_cursor + n - 1)
        y_ref = Reference(ws, min_col=2, min_row=row_cursor, max_row=row_cursor + n - 1)
        series = Series(y_ref, x_ref, title=f"클러스터{c}")
        series.marker = Marker(symbol="circle", size=6)
        series.marker.graphicalProperties.solidFill = CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
        series.marker.graphicalProperties.line.noFill = True
        series.graphicalProperties.line.noFill = True
        scatter.series.append(series)
        row_cursor += n
    ws.add_chart(scatter, f"H{chart_anchor_row + 24}")

    autosize_columns(ws)
    return ws


def build_raw_sheet(wb, ctx):
    ws = wb.create_sheet("원본데이터_클러스터라벨")
    df = ctx["raw_with_labels"]

    for j, col in enumerate(df.columns, start=1):
        ws.cell(row=1, column=j, value=col)
    for i, r in enumerate(df.itertuples(index=False), start=2):
        for j, v in enumerate(r, start=1):
            cell = ws.cell(row=i, column=j, value=v)
            if isinstance(v, float):
                cell.number_format = "0.00"

    n_rows = len(df) + 1
    n_cols = len(df.columns)
    last_col = get_column_letter(n_cols)
    table = Table(displayName="원본데이터", ref=f"A1:{last_col}{n_rows}")
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False,
        showRowStripes=True, showColumnStripes=False,
    )
    ws.add_table(table)
    ws.freeze_panes = "A2"
    autosize_columns(ws)
    return ws


def build_workbook(ctx, output_path):
    wb = Workbook()
    build_overview_sheet(wb, ctx)
    build_profile_sheet(wb, ctx)
    build_chart_sheet(wb, ctx)
    build_raw_sheet(wb, ctx)
    wb.save(output_path)
    return output_path
