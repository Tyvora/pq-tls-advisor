# -*- coding: utf-8 -*-
"""
StarShield — KB visual report generator.
Reads database/kb.sqlite (READ-ONLY) and emits a self-contained, printable,
bilingual (Arabic + English) HTML report: summary cards + the problem x
mitigation decision matrix, colour-coded by relation type.

Run:  python reports/build_kb_report.py
Out:  reports/kb_report.html   (open in a browser, then Print -> Save as PDF)
"""
import os
import sqlite3
import html
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "database", "kb.sqlite")
OUT = os.path.join(HERE, "kb_report.html")


def esc(s):
    return html.escape(str(s) if s is not None else "")


# relation_type -> (code, arabic, english, fg colour, bg colour)
REL = {
    "mitigates":                 ("M", "يعالج",              "mitigates",            "#146c41", "#e7f6ee"),
    "conditionally_mitigates":   ("C", "يعالج بشروط",   "conditional",          "#3f8f63", "#edf7f0"),
    "reduces_impact":            ("R", "يقلّل الأثر",   "reduces impact",       "#2565a8", "#e8f1fa"),
    "detects":                   ("D", "يكشف",                    "detects",              "#0f8b98", "#e5f5f6"),
    "prevents_future_occurrence":("P", "يمنع التكرار","prevents recurrence",  "#5647ad", "#ecebf8"),
    "provides_assurance":        ("A", "يوفّر ضمانًا","assurance",           "#5c6470", "#eef0f2"),
    "introduces":                ("I", "يُدخل مشكلة",    "introduces problem",   "#b45f0e", "#fbefe2"),
    "worsens":                   ("W", "يفاقم",              "worsens",              "#b52626", "#fbe9e9"),
}
# lower index = higher precedence when a cell carries several relations
PRIORITY = [
    "mitigates", "conditionally_mitigates", "reduces_impact", "detects",
    "prevents_future_occurrence", "provides_assurance", "introduces", "worsens",
]

FAMILY_AR = {
    "clienthello_size_transport": "حجم ClientHello والنقل",
    "middlebox_compatibility":    "توافق الوسطاء (Middlebox)",
    "certificate_flight":         "حجم رحلة الشهادات",
    "latency_transport":          "الكمون والنقل",
    "security_advisory":          "إرشادات أمنية ومعمارية",
    "ecosystem":                  "النظام البيئي",
}


def load(con):
    cur = con.cursor()
    scalar = lambda q: cur.execute(q).fetchone()[0]

    tables = [r[0] for r in cur.execute(
        "select name from sqlite_master where type='table'").fetchall()]
    total_rows = sum(cur.execute('select count(*) from "%s"' % t).fetchone()[0]
                     for t in tables)

    counts = {
        "problems":   scalar("select count(*) from core_problems"),
        "families":   scalar("select count(*) from problem_families"),
        "mitigations":scalar("select count(*) from mitigations"),
        "relations":  scalar("select count(*) from problem_mitigation_relations"),
        "reltypes":   scalar("select count(distinct relation_type) from problem_mitigation_relations"),
        "references": scalar('select count(*) from "references"'),
        "claims":     scalar("select count(*) from problem_claims"),
        "sources":    scalar("select count(*) from source_records"),
        "tables":     len(tables),
        "rows":       total_rows,
    }

    con.row_factory = sqlite3.Row
    cur = con.cursor()
    families = cur.execute(
        "select family_id, name, description from problem_families").fetchall()
    problems = cur.execute(
        "select problem_id, title, family_id, display_summary, tls_location, "
        "root_cause from core_problems").fetchall()
    mits = cur.execute(
        "select mitigation_id, name, status, citation from mitigations").fetchall()

    rels = {}
    for r in cur.execute("select problem_id, mitigation_id, relation_type, "
                         "condition_note from problem_mitigation_relations"):
        rels.setdefault((r["problem_id"], r["mitigation_id"]), []).append(
            (r["relation_type"], r["condition_note"]))

    return counts, families, problems, mits, rels


def build_html(counts, families, problems, mits, rels):
    pnum = lambda pid: int("".join(ch for ch in pid if ch.isdigit()) or 0)
    fam_order = [f["family_id"] for f in families]
    problems_sorted = sorted(
        problems, key=lambda p: (fam_order.index(p["family_id"]), pnum(p["problem_id"])))
    by_family = {}
    for p in problems_sorted:
        by_family.setdefault(p["family_id"], []).append(p)

    ncol = len(mits) + 1
    stamp = datetime.date.today().isoformat()

    # ---- summary cards ----
    cards = [
        (counts["problems"],    "مشاكل أساسية", "Core problems"),
        (counts["families"],    "عائلات",                 "Families"),
        (counts["mitigations"], "حلول",                             "Mitigations"),
        (counts["relations"],   "علاقات",                 "Relations"),
        (counts["reltypes"],    "أنواع علاقات", "Relation types"),
        (counts["claims"],      "ادعاءات موثّقة", "Evidence claims"),
        (counts["references"],  "مراجع",                       "References"),
        (counts["rows"],        "إجمالي العناصر", "Total records"),
    ]
    card_html = "\n".join(
        '<div class="card"><div class="num">{n}</div>'
        '<div class="lab-ar">{ar}</div><div class="lab-en">{en}</div></div>'.format(
            n=n, ar=ar, en=en) for n, ar, en in cards)

    # ---- legend ----
    legend_html = "\n".join(
        '<div class="lg"><span class="chip" style="background:{bg};color:{fg}">{code}</span>'
        '<span class="lg-ar">{ar}</span><span class="lg-en">{en}</span></div>'.format(
            bg=bg, fg=fg, code=code, ar=ar, en=en)
        for rt, (code, ar, en, fg, bg) in REL.items())

    # ---- matrix header ----
    head_cells = ['<th class="corner"><span>Problem \\ Mitigation</span></th>']
    for m in mits:
        tip = "{id} — {name} [{status}]".format(
            id=m["mitigation_id"], name=m["name"], status=m["status"])
        head_cells.append(
            '<th class="mh" title="{tip}"><div class="rot">{id}</div></th>'.format(
                tip=esc(tip), id=esc(m["mitigation_id"])))
    head_row = "<tr>" + "".join(head_cells) + "</tr>"

    # ---- matrix body ----
    body_rows = []
    for fam in families:
        fid = fam["family_id"]
        if fid not in by_family:
            continue
        fam_label = "{ar} <span class='fam-en'>/ {en}</span>".format(
            ar=FAMILY_AR.get(fid, fid), en=esc(fam["name"]))
        body_rows.append(
            '<tr class="famrow"><th colspan="{c}" title="{d}">{lab}</th></tr>'.format(
                c=ncol, d=esc(fam["description"]), lab=fam_label))
        for p in by_family[fid]:
            rowh_tip = "{id}: {sum} | {loc}".format(
                id=p["problem_id"], sum=p["display_summary"], loc=p["tls_location"])
            cells = ['<th class="rowh" title="{tip}">'
                     '<span class="pid">{id}</span>'
                     '<span class="ptitle">{title}</span></th>'.format(
                         tip=esc(rowh_tip), id=esc(p["problem_id"]),
                         title=esc(p["title"]))]
            for m in mits:
                key = (p["problem_id"], m["mitigation_id"])
                if key in rels:
                    entries = rels[key]
                    types = [t for t, _ in entries]
                    primary = min(types, key=lambda t: PRIORITY.index(t))
                    codes = "".join(dict.fromkeys(REL[t][0] for t in types))
                    fg, bg = REL[primary][3], REL[primary][4]
                    tip = "{id} × {mid}\n".format(
                        id=p["problem_id"], mid=m["mitigation_id"]) + "\n".join(
                        "• {ar} ({en}){note}".format(
                            ar=REL[t][1], en=REL[t][2],
                            note=(": " + n) if n else "") for t, n in entries)
                    cells.append(
                        '<td class="c" style="background:{bg};color:{fg}" '
                        'title="{tip}">{codes}</td>'.format(
                            bg=bg, fg=fg, tip=esc(tip), codes=codes))
                else:
                    cells.append('<td class="e"></td>')
            body_rows.append("<tr>" + "".join(cells) + "</tr>")
    matrix_body = "\n".join(body_rows)

    density = "{:.1f}".format(100.0 * counts["relations"] /
                              (counts["problems"] * counts["mitigations"]))

    return TEMPLATE.format(
        stamp=stamp, cards=card_html, legend=legend_html,
        head=head_row, body=matrix_body,
        p=counts["problems"], m=counts["mitigations"], r=counts["relations"],
        rt=counts["reltypes"], f=counts["families"], rows=counts["rows"],
        tables=counts["tables"], density=density)


TEMPLATE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>StarShield — قاعدة المعرفة | Knowledge Base</title>
<style>
  :root {{ --ink:#1a2230; --muted:#5c6470; --line:#dfe3ea; --bg:#f6f8fb; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:"Segoe UI",Tahoma,Arial,sans-serif; color:var(--ink);
         background:var(--bg); margin:0; padding:28px; }}
  .sheet {{ max-width:1180px; margin:0 auto; background:#fff; border:1px solid var(--line);
           border-radius:14px; padding:30px 34px; box-shadow:0 6px 24px rgba(20,30,50,.06); }}
  header h1 {{ margin:0; font-size:26px; letter-spacing:.2px; }}
  header .en {{ direction:ltr; color:var(--muted); font-size:14px; margin-top:2px; }}
  header .lead {{ margin:12px 0 0; color:var(--muted); font-size:14px; line-height:1.7; }}
  .cards {{ display:grid; grid-template-columns:repeat(8,1fr); gap:10px; margin:22px 0 8px; }}
  .card {{ background:var(--bg); border:1px solid var(--line); border-radius:10px;
          padding:12px 8px; text-align:center; }}
  .card .num {{ font-size:24px; font-weight:700; color:#12315e; }}
  .card .lab-ar {{ font-size:12px; margin-top:3px; }}
  .card .lab-en {{ font-size:10px; color:var(--muted); direction:ltr; }}
  .legend {{ display:flex; flex-wrap:wrap; gap:8px 16px; margin:16px 0 6px;
            padding:12px 14px; background:var(--bg); border:1px solid var(--line); border-radius:10px; }}
  .lg {{ display:flex; align-items:center; gap:6px; font-size:12px; }}
  .chip {{ display:inline-flex; width:22px; height:20px; align-items:center; justify-content:center;
          border-radius:5px; font-weight:700; font-size:11px; }}
  .lg-en {{ direction:ltr; color:var(--muted); font-size:10px; }}
  .sec {{ margin:26px 0 10px; font-size:15px; font-weight:700; }}
  .sec .en {{ direction:ltr; color:var(--muted); font-weight:400; font-size:12px; }}
  .matrix-wrap {{ overflow-x:auto; direction:ltr; border:1px solid var(--line); border-radius:10px; }}
  table.m {{ border-collapse:collapse; font-size:11px; }}
  table.m th, table.m td {{ border:1px solid #eceef2; }}
  th.corner {{ position:sticky; left:0; z-index:3; background:#fff; min-width:220px;
              text-align:left; vertical-align:bottom; padding:6px; color:var(--muted); }}
  th.mh {{ height:120px; width:24px; padding:0; background:#fbfcfe; }}
  th.mh .rot {{ writing-mode:vertical-rl; transform:rotate(180deg); white-space:nowrap;
               font-weight:600; font-size:10px; padding:6px 2px; color:#33405a; }}
  th.rowh {{ position:sticky; left:0; z-index:2; background:#fff; text-align:left;
            min-width:220px; max-width:220px; padding:5px 8px; }}
  th.rowh .pid {{ font-weight:700; color:#12315e; margin-right:6px; }}
  th.rowh .ptitle {{ color:#33405a; font-weight:400; }}
  tr.famrow th {{ background:#12315e; color:#fff; text-align:left; padding:6px 10px;
                 font-size:12px; position:sticky; left:0; }}
  tr.famrow .fam-en {{ opacity:.75; font-weight:400; font-size:11px; }}
  td.c {{ text-align:center; font-weight:700; font-size:10px; width:24px; height:24px; }}
  td.e {{ background:#fcfcfd; }}
  footer {{ margin-top:20px; padding-top:14px; border-top:1px solid var(--line);
           color:var(--muted); font-size:12px; display:flex; justify-content:space-between; }}
  footer .en {{ direction:ltr; }}
  @media print {{
    body {{ background:#fff; padding:0; }}
    .sheet {{ border:none; box-shadow:none; border-radius:0; max-width:none; }}
    .matrix-wrap {{ overflow:visible; }}
    * {{ -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
  }}
</style>
</head>
<body>
<div class="sheet">
  <header>
    <h1>StarShield — خريطة قاعدة المعرفة</h1>
    <div class="en">Post-Quantum TLS Decision Knowledge Base — Problem × Mitigation Matrix</div>
    <p class="lead">
      قاعدة المعرفة تربط <b>{p} مشكلة أساسية</b> (ضمن {f} عائلات)
      بـ <b>{m} حلّاً</b> عبر <b>{r} علاقة صريحة</b> موزّعة على <b>{rt} أنواع</b> —
      ليس كل حلّ مناسبًا: بعضها يُعالج، وبعضها يُفاقم أو يُدخل مشكلة جديدة.
      <span style="direction:ltr;display:inline-block">(matrix density: {density}% of {p}×{m} cells are active)</span>
    </p>
  </header>

  <div class="cards">{cards}</div>

  <div class="sec">مفتاح أنواع العلاقات <span class="en">/ Relation legend</span></div>
  <div class="legend">{legend}</div>

  <div class="sec">المصفوفة: المشاكل × الحلول
    <span class="en">/ Problem × Mitigation matrix (rows grouped by family)</span></div>
  <div class="matrix-wrap">
    <table class="m">
      <thead>{head}</thead>
      <tbody>{body}</tbody>
    </table>
  </div>

  <footer>
    <span>المصدر: <b>database/kb.sqlite</b> · وُلّد تلقائيًا · {stamp}</span>
    <span class="en">{rows} records · {tables} tables · auto-generated (read-only)</span>
  </footer>
</div>
</body>
</html>"""


def main():
    con = sqlite3.connect(DB)
    try:
        counts, families, problems, mits, rels = load(con)
    finally:
        con.close()
    doc = build_html(counts, families, problems, mits, rels)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    print("wrote", OUT)
    print("problems=%(problems)s families=%(families)s mitigations=%(mitigations)s "
          "relations=%(relations)s reltypes=%(reltypes)s rows=%(rows)s" % counts)


if __name__ == "__main__":
    main()
