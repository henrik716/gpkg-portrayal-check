"""The figures on the pages: inline SVG and HTML, built from the same data as the tables, with no script library.

Colours: the five finding categories take categorical hues, in an order checked for separation under colour
blindness on both themes' card surfaces (white and #1f2229). The outcomes take the status colours for differs and
unspecified and greys for the rest, never green: the pages check against a draft and shouldn't read as a test
report. Every coloured mark also has a text label, a count or a tooltip, since some of the hues are below 3:1 on
white.
"""

from __future__ import annotations

import html
from collections import Counter, defaultdict

from gpkg_portrayal.findings import CATEGORIES
from gpkg_portrayal.spec_model import sql_tables, text_tables

CATEGORY_ORDER = list(CATEGORIES)
OUTCOME_ORDER = ["holds", "differs", "unspecified", "not-checked", "not-applicable"]

LIGHT = {
    "cat-contradiction": "#257de0", "cat-inconsistent": "#00b894", "cat-unstated": "#6a4ce2",
    "cat-missing": "#ee7fac", "cat-editorial": "#008a17",
    "o-holds": "#8a8f98", "o-differs": "#dc3c3d", "o-unspecified": "#fbb315",
    "o-not-checked": "#c9ccd1", "o-not-applicable": "#e3e5e8", "series": "#257de0",
}
DARK = {
    "cat-contradiction": "#338ced", "cat-inconsistent": "#00a888", "cat-unstated": "#9887ef",
    "cat-missing": "#e24d8b", "cat-editorial": "#0aac23",
    "o-holds": "#8a8f98", "o-differs": "#dc3c3d", "o-unspecified": "#fbb315",
    "o-not-checked": "#4a4f58", "o-not-applicable": "#3a3f47", "series": "#338ced",
}


def _vars(colours: dict[str, str]) -> str:
    return " ".join(f"--{k}:{v};" for k, v in colours.items())


CSS = f""":root {{ {_vars(LIGHT)} }}
:root[data-theme="dark"] {{ {_vars(DARK)} }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {_vars(DARK)} }} }}
.sw {{ display:inline-block; width:10px; height:10px; border-radius:2px; vertical-align:-1px; margin-right:5px; }}
.dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; vertical-align:-1px; }}
.dot.stand-in {{ background:transparent !important; border:2px solid; }}
.marks {{ display:inline-flex; gap:2px; flex-wrap:wrap; vertical-align:middle; max-width:300px; margin-left:6px; }}
.marks .sw {{ margin:0; }}
.stack {{ display:flex; gap:2px; height:14px; margin:6px 0; }}
.stack span {{ display:block; height:100%; min-width:3px; }}
.stack span:first-child {{ border-radius:4px 0 0 4px; }} .stack span:last-child {{ border-radius:0 4px 4px 0; }}
.stack span:only-child {{ border-radius:4px; }}
.legend {{ display:flex; flex-wrap:wrap; gap:4px 16px; font-size:13px; color:var(--muted); margin:4px 0 10px; }}
.legend b {{ color:var(--fg); font-weight:600; }}
.bars {{ display:grid; grid-template-columns: max-content 1fr; gap:4px 14px; align-items:center; max-width:900px; }}
.bars .name {{ font-size:13px; }}
.glance {{ min-width:820px; }} .glance td, .glance th {{ font-size:13px; }} .glance td.num {{ font-variant-numeric:tabular-nums; text-align:right; width:64px; }}
.glance th.num {{ text-align:right; }}
.figure {{ overflow-x:auto; }} .figure svg {{ display:block; width:100%; height:auto; }}
.figure.wide svg {{ min-width:900px; }} .figure.mid svg {{ min-width:640px; }}
.sprite-wrap {{ display:flex; gap:24px; flex-wrap:wrap; align-items:flex-start; }}
.sprite-wrap .figure {{ flex: 1 1 560px; }} .sprite-wrap table {{ width:auto; flex: 0 1 380px; }}
.sprite-wrap td {{ white-space:nowrap; }}
svg a {{ text-decoration:none; }}
svg text {{ fill:var(--fg); font-family:"IBM Plex Sans", system-ui, sans-serif; font-size:12px; }}
svg .mono {{ font-family:"IBM Plex Mono", ui-monospace, Consolas, monospace; }}
svg .muted {{ fill:var(--muted); }} svg .small {{ font-size:11px; }} svg .bold {{ font-weight:600; }}
svg .box {{ fill:var(--card); stroke:var(--line); stroke-width:1.5; }}
svg a:hover .box, svg a:focus .box {{ stroke:var(--accent); }}
svg .frame {{ fill:none; stroke:var(--line); stroke-width:1.5; }}
svg .sep {{ stroke:var(--line); }}
svg .edge {{ stroke:var(--muted); stroke-width:1.5; fill:none; }} svg .edge.loose {{ stroke-dasharray:5 4; }}
svg .arrow {{ fill:var(--muted); }}
svg .ghost {{ fill:none; stroke:var(--muted); stroke-dasharray:4 3; }}
svg .link {{ stroke:var(--muted); stroke-width:1.5; fill:none; opacity:.5; }}
svg .link.on {{ stroke:var(--accent); opacity:1; stroke-width:2.5; }}
svg .node.idle {{ opacity:.5; }}
svg .node.on .box {{ stroke:var(--accent); }}
svg .sprite {{ fill:var(--series); }}
svg .extent {{ fill:none; stroke:var(--muted); stroke-dasharray:4 3; }}
"""

NETWORK_SCRIPT = """<script>
(() => {
  const links = [...document.querySelectorAll("svg .link")], nodes = [...document.querySelectorAll("svg .node[data-k]")];
  const mark = (k, on) => {
    for (const l of links) if (l.dataset.a === k || l.dataset.b === k) l.classList.toggle("on", on);
    for (const n of nodes) if (n.dataset.k === k) n.classList.toggle("on", on);
  };
  for (const n of nodes) {
    n.addEventListener("mouseenter", () => mark(n.dataset.k, true));
    n.addEventListener("mouseleave", () => mark(n.dataset.k, false));
  }
})();
</script>"""


def esc(text) -> str:
    return html.escape(str(text), quote=True)


def swatch(var: str, label: str = "", cls: str = "sw") -> str:
    title = f' title="{esc(label)}"' if label else ""
    return f'<span class="{cls}" style="background:var(--{var})"{title}></span>'


# --- legends and bars ---

def category_legend(counts: Counter) -> str:
    return '<div class="legend">' + "".join(
        f"<span>{swatch('cat-' + c)}{esc(c)} <b>{counts[c]}</b></span>" for c in CATEGORY_ORDER) + "</div>"


def category_bar(counts: Counter) -> str:
    """One stacked bar of the open findings by category, with its legend (which also keys the blocks below)."""
    total = sum(counts.values()) or 1
    segments = "".join(
        f'<span style="width:{100 * counts[c] / total:.2f}%;background:var(--cat-{c})" '
        f'title="{esc(c)}: {counts[c]}"></span>' for c in CATEGORY_ORDER if counts[c])
    return f'<div class="stack" role="img" aria-label="Open findings by category">{segments}</div>{category_legend(counts)}'


def outcome_legend(with_stand_in: bool = True) -> str:
    items = [f"<span>{swatch('o-' + o, cls='dot')} {esc(o)}</span>" for o in OUTCOME_ORDER]
    if with_stand_in:
        items.append('<span><span class="dot stand-in" style="border-color:var(--o-holds)"></span> '
                     "hollow: rests on a stand-in</span>")
    return '<div class="legend">' + "".join(items) + "</div>"


def outcome_bars(rows: list[tuple[str, Counter]]) -> str:
    """Stacked bars of outcomes on one scale: the longest bar is the largest total."""
    longest = max((sum(c.values()) for _, c in rows), default=1) or 1
    out = []
    for name, c in rows:
        total = sum(c.values())
        segments = "".join(
            f'<span style="width:{100 * c[o] / total:.2f}%;background:var(--o-{o})" title="{esc(o)}: {c[o]}"></span>'
            for o in OUTCOME_ORDER if c[o])
        text = " · ".join(f"{c[o]} {o}" for o in OUTCOME_ORDER if c[o])
        out.append(f'<div class="name">{esc(name)} <b>{total}</b></div>'
                   f'<div><div class="stack" style="width:{100 * total / longest:.2f}%" role="img" '
                   f'aria-label="{esc(name)}: {esc(text)}">{segments}</div>'
                   f'<div class="legend" style="margin:0">{esc(text)}</div></div>')
    return f'<div class="bars">{"".join(out)}</div>'


# --- the requirements at a glance ---

def glance_table(rows: list[dict]) -> str:
    """One line per requirement. Each row: ident, slug, checks, cases, findings [(category, id, summary)],
    results [(outcome, label, stand_in)]."""
    body = []
    for r in rows:
        findings = sorted(r["findings"], key=lambda f: CATEGORY_ORDER.index(f[0]))
        blocks = "".join(swatch("cat-" + c, f"{c}: {summary} ({fid})") for c, fid, summary in findings)
        results = sorted(r["results"], key=lambda x: (OUTCOME_ORDER.index(x[0]), x[2]))
        dots = "".join(
            f'<span class="dot stand-in" style="border-color:var(--o-{o})" title="{esc(label)}: {o}, rests on a stand-in">'
            "</span>" if stand_in else swatch("o-" + o, f"{label}: {o}", cls="dot")
            for o, label, stand_in in results)
        resting = sum(1 for x in results if x[2])
        result_text = f"{len(results)}" + (f" ({resting} on stand-ins)" if resting else "") if results else "none"
        body.append(
            f'<tr><td><a href="#{r["slug"]}"><code>{esc(r["ident"])}</code></a></td>'
            f'<td class="num">{r["checks"]}</td><td class="num">{r["cases"]}</td>'
            f'<td>{len(findings)}<span class="marks">{blocks}</span></td>'
            f'<td>{result_text}<span class="marks">{dots}</span></td></tr>')
    return ('<div class="table-wrap"><table class="glance"><thead><tr><th>Requirement</th><th class="num">Checks</th>'
            '<th class="num">Cases</th><th>Open findings</th><th>24-010 results</th></tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>")


# --- the tables of the two documents ---

BOX_W, HEAD, ROW, PAD = 240, 46, 18, 10
COLUMNS_X = {0: 10, 1: 220, 2: 630, 3: 930, 4: 1210}
GHOST_W = 150
PLACE = {
    "gpkgext_sa_reference": (1, 0), "gpkgext_semantic_annotations": (1, 2),
    "gpkgext_styles": (2, 0), "gpkgext_stylesheets": (2, 2),
    "gpkgext_symbols": (3, 0), "gpkgext_symbol_images": (3, 1), "gpkgext_symbol_content": (3, 2),
    "gpkgext_fonts": (4, 0),
}
ARROW = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
         'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arrow"/></marker></defs>')


def _tag(column) -> str:
    if column.primary_key:
        return "PK"
    if column.foreign_key:
        return "FK"
    return "BLOB" if column.blob else ("optional" if column.optional else "")


def table_diagram(snapshot: dict, open_findings: Counter, slug) -> tuple[str, str]:
    """The tables as the requirement text describes them, with their references; and a note on columns the
    example SQL has but the text doesn't list."""
    tables = text_tables(snapshot)
    if set(tables) != set(PLACE):
        raise ValueError(f"tables without a place in the diagram: {sorted(set(tables) ^ set(PLACE))}")
    height = {name: HEAD + ROW * len(t.columns) + PAD for name, t in tables.items()}
    rows = sorted({r for _, r in PLACE.values()})
    row_h = {r: max(height[n] for n, (_, rr) in PLACE.items() if rr == r) for r in rows}
    row_y, y = {}, 56
    for r in rows:
        row_y[r] = y
        y += row_h[r] + 46
    total_h = y - 46 + 24
    box = {n: (COLUMNS_X[c], row_y[r], BOX_W, height[n]) for n, (c, r) in PLACE.items()}

    out = [(f'<svg viewBox="0 0 {COLUMNS_X[4] + BOX_W + 24} {total_h}" role="img" '
           'aria-label="The tables of OGC 24-050 and 24-049 and how they refer to each other">'), ARROW]
    # The frames of the two documents.
    docs = snapshot["documents"]
    for document, cols in (("semantic-annotations", (1, 1)), ("styling", (2, 4))):
        x0, x1 = COLUMNS_X[cols[0]] - 14, COLUMNS_X[cols[1]] + BOX_W + 14
        out.append(f'<rect class="frame" x="{x0}" y="22" width="{x1 - x0}" height="{total_h - 30}" rx="12"/>'
                   f'<text x="{x0 + 12}" y="42" class="bold">OGC {esc(docs[document]["docnumber"])}</text>')
    # Any other table that gpkgext_sa_reference can name.
    gx, gy = COLUMNS_X[0], row_y[0]
    out.append(f'<rect class="ghost" x="{gx}" y="{gy}" width="{GHOST_W}" height="64" rx="8"/>'
               f'<text x="{gx + 10}" y="{gy + 20}" class="small muted">any other table:</text>'
               f'<text x="{gx + 10}" y="{gy + 37}" class="small mono">gpkg_contents,</text>'
               f'<text x="{gx + 10}" y="{gy + 53}" class="small mono">tile tables, …</text>')
    # The references the text names as foreign keys: arrows from the column's table to the one it refers to.
    for name, t in tables.items():
        x, y0, w, h = box[name]
        for i, (cname, column) in enumerate(t.columns.items()):
            target = column.foreign_key
            if not target or target not in box:
                continue
            tx, ty, _tw, th = box[target]
            cx = x + w / 2 + (18 if PLACE[target][1] > PLACE[name][1] else -18)
            if PLACE[target][0] == PLACE[name][0]:
                y_from, y_to = (y0, ty + th) if ty < y0 else (y0 + h, ty)
                out.append(f'<line class="edge" x1="{cx}" y1="{y_from}" x2="{cx}" y2="{y_to}" marker-end="url(#arr)"/>'
                           f'<text x="{cx + 6}" y="{(y_from + y_to) / 2 + 4}" class="small mono muted">{esc(cname)}</text>')
            else:
                out.append(f'<line class="edge" x1="{x + w}" y1="{y0 + HEAD + ROW * i + 9}" x2="{tx}" y2="{ty + 23}" '
                           'marker-end="url(#arr)"/>')
    # References by value, which the text describes in words.
    sx, sy, sw, _ = box["gpkgext_sa_reference"]
    stx, sty, _, _ = box["gpkgext_styles"]
    ssx, ssy, _, _ = box["gpkgext_stylesheets"]
    ax, ay, aw, _ = box["gpkgext_semantic_annotations"]
    mid = (sx + sw + stx) / 2
    out += [
        f'<line class="edge loose" x1="{sx + sw}" y1="{sy + 23}" x2="{stx}" y2="{sty + 23}" marker-end="url(#arr)"/>',
        f'<text x="{mid}" y="{sy + 2}" text-anchor="middle" class="small muted">a row of any table,</text>',
        f'<text x="{mid}" y="{sy + 16}" text-anchor="middle" class="small muted">by table_name and key_value</text>',
        f'<line class="edge loose" x1="{sx}" y1="{sy + 23}" x2="{gx + GHOST_W}" y2="{gy + 23}" marker-end="url(#arr)"/>',
        f'<line class="edge loose" x1="{ssx}" y1="{ssy + 23}" x2="{ax + aw}" y2="{ay + 23}" marker-end="url(#arr)"/>',
        f'<text x="{(ax + aw + ssx) / 2}" y="{ssy + 2}" text-anchor="middle" class="small muted">a source url is a</text>',
        f'<text x="{(ax + aw + ssx) / 2}" y="{ssy + 16}" text-anchor="middle" class="small muted">GeoDataClass uri</text>',
        f'<text x="{(ax + aw + ssx) / 2}" y="{ssy + 44}" text-anchor="middle" class="small muted">(/mapboxgl-style, part 2)</text>',
    ]
    # The boxes, each a link to its requirement.
    for name, t in tables.items():
        x, y0, w, h = box[name]
        n = open_findings[t.requirement]
        short = "…/" + t.requirement.rsplit("/", 1)[-1]
        finding_text = f"{n} open finding{'s' if n != 1 else ''}"
        lines = [f'<a href="#{slug(t.requirement)}"><title>{esc(name)}: {esc(t.requirement)}, {finding_text}</title>',
                 f'<rect class="box" x="{x}" y="{y0}" width="{w}" height="{h}" rx="8"/>',
                 f'<text x="{x + 10}" y="{y0 + 19}" class="mono bold">{esc(name)}</text>',
                 f'<text x="{x + 10}" y="{y0 + 36}" class="small muted">{esc(short)} · {finding_text}</text>',
                 f'<line class="sep" x1="{x}" y1="{y0 + HEAD - 2}" x2="{x + w}" y2="{y0 + HEAD - 2}"/>']
        for i, (cname, column) in enumerate(t.columns.items()):
            ty = y0 + HEAD + ROW * i + 13
            lines.append(f'<text x="{x + 10}" y="{ty}" class="small mono">{esc(cname)}</text>')
            if tag := _tag(column):
                lines.append(f'<text x="{x + w - 10}" y="{ty}" text-anchor="end" class="small muted">{tag}</text>')
        out.append("".join(lines) + "</a>")
    out.append("</svg>")

    sql = sql_tables(snapshot)
    extra = [f"<code>{esc(n)}.{esc(c)}</code>" for n, t in tables.items() if n in sql
             for c in sql[n].columns if c not in t.columns]
    note = ("The columns are those the requirement text lists" + (
        "; the example SQL also has " + ", ".join(extra) if extra else "") + ".")
    return f'<div class="figure wide">{"".join(out)}</div>', note


# --- the 24-010 example ---

def sa_network(rows: dict[str, list[tuple]]) -> str:
    """Which styles and which other rows gpkgext_sa_reference ties to each GeoDataClass, as far as it is shown."""
    styles = rows["styles"]
    classes = rows["sa"]
    contents = {rowid: name for rowid, name, _ in rows["contents"]}
    style_links = [(int(key), sa) for table, _, key, sa in rows["sa_reference"] if table == "gpkgext_styles"]
    groups: dict[tuple[str, str, int], list[int]] = defaultdict(list)
    for table, column, key, sa in rows["sa_reference"]:
        if table != "gpkgext_styles":
            groups[(table, column, sa)].append(int(key))
    data = []
    for (table, column, sa), keys in groups.items():
        if table == "gpkg_contents":
            label = "gpkg_contents: " + ", ".join(str(contents.get(k, k)) for k in keys)
        elif len(keys) > 1:
            label = f"{table} {column} {min(keys)}–{max(keys)} ({len(keys)} rows)"
        else:
            label = f"{table} {column} {keys[0]}"
        data.append((f"d{len(data)}", label, sa))

    step, nh = 34, 26
    top = 40
    span = max(len(styles), len(data), len(classes)) * step

    def ys(n: int) -> list[float]:
        gap = span / n
        return [top + gap * i + (gap - nh) / 2 for i in range(n)]

    sx, sw, cx, cw, dx, dw = 10, 260, 430, 160, 760, 300
    style_y = dict(zip([s[0] for s in styles], ys(len(styles)), strict=True))
    class_y = dict(zip([c[0] for c in classes], ys(len(classes)), strict=True))
    data_y = dict(zip([d[0] for d in data], ys(len(data)) if data else [], strict=True))
    linked = {s for s, _ in style_links}
    height = top + span + 10
    out = [(f'<svg viewBox="0 0 {dx + dw + 10} {height}" role="img" '
           'aria-label="Styles and other rows tied to each GeoDataClass in gpkgext_sa_reference">'),
           f'<text x="{sx}" y="20" class="small muted bold">gpkgext_styles</text>',
           f'<text x="{cx}" y="20" class="small muted bold">GeoDataClasses</text>',
           f'<text x="{dx}" y="20" class="small muted bold">other rows tied to them</text>']

    def curve(x1, y1, x2, y2) -> str:
        m = (x1 + x2) / 2
        return f"M{x1},{y1} C{m},{y1} {m},{y2} {x2},{y2}"

    for style_id, sa in style_links:
        if style_id in style_y and sa in class_y:
            out.append(f'<path class="link" data-a="s{style_id}" data-b="c{sa}" '
                       f'd="{curve(sx + sw, style_y[style_id] + nh / 2, cx, class_y[sa] + nh / 2)}"/>')
    for key, _, sa in data:
        if sa in class_y:
            out.append(f'<path class="link" data-a="{key}" data-b="c{sa}" '
                       f'd="{curve(dx, data_y[key] + nh / 2, cx + cw, class_y[sa] + nh / 2)}"/>')

    def node(key, x, y, w, text, title, idle=False) -> str:
        return (f'<g class="node{" idle" if idle else ""}" data-k="{key}"><title>{esc(title)}</title>'
                f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{nh}" rx="6"/>'
                f'<text x="{x + 9}" y="{y + 17}" class="small mono">{esc(text)}</text></g>')

    for style_id, name in styles:
        n = sum(1 for s, _ in style_links if s == style_id)
        out.append(node(f"s{style_id}", sx, style_y[style_id], sw, f"{style_id} {name}",
                        f"style {style_id}, {name}: tied to {n} GeoDataClass{'es' if n != 1 else ''}",
                        idle=style_id not in linked))
    for sa_id, title, uri in classes:
        out.append(node(f"c{sa_id}", cx, class_y[sa_id], cw, f"{sa_id} {title}", f"{title}: {uri}"))
    for key, label, sa in data:
        out.append(node(key, dx, data_y[key], dw, label, label))
    out.append("</svg>")
    return f'<div class="figure wide">{"".join(out)}</div>'


def sprite_layout(rows: dict[str, list[tuple]]) -> tuple[str, str, str]:
    """Where the symbol images sit, from their offsets and sizes; a table of them; and which sheets they use."""
    images = rows["symbol_images"]
    names = dict(rows["symbols"])
    content_uri = dict(rows["symbol_content"])
    s = 1.4
    max_x = max(ox + w for _, _, _, w, _, ox, _ in images)
    max_y = max(oy + h for _, _, _, _, h, _, oy in images)
    margin_top, margin = 30, 12
    out = [(f'<svg viewBox="0 0 {max_x * s + 2 * margin} {max_y * s + margin_top + 40}" role="img" '
           'aria-label="Where the symbol images sit, from their offsets and sizes">'),
           f'<rect class="extent" x="{margin}" y="{margin_top}" width="{max_x * s}" height="{max_y * s}"/>',
           (f'<text x="{margin}" y="{margin_top + max_y * s + 18}" class="small muted">The dashed box is the extent '
           f"of the symbols, {max_x} × {max_y} px; the sheet's own size isn't in the figures.</text>")]
    last: list[tuple[float, float]] = []
    for image_id, symbol_id, _, w, h, ox, oy in sorted(images, key=lambda r: (r[6], r[5])):
        x, y = margin + ox * s, margin_top + oy * s
        out.append(f'<rect class="sprite" x="{x}" y="{y}" width="{max(w * s, 2)}" height="{max(h * s, 2)}" rx="1">'
                   f"<title>{image_id}: {esc(names.get(symbol_id, symbol_id))}, {w} × {h} px at ({ox}, {oy})</title></rect>")
        lx = x + w * s / 2
        below = any(abs(lx - px) < 11 and abs(y - py) < 20 for px, py in last)
        ly = y + h * s + 12 if below else y - 4
        last.append((lx, y if not below else y + 1000))
        out.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" class="small bold">{image_id}</text>')
    out.append("</svg>")
    table = ('<table><thead><tr><th>Id</th><th>Symbol</th><th>Size</th><th>Offset</th></tr></thead><tbody>'
             + "".join(f"<tr><td>{i}</td><td><code>{esc(names.get(sid, sid))}</code></td><td>{w} × {h}</td>"
                       f"<td>{ox}, {oy}</td></tr>" for i, sid, _, w, h, ox, oy in images)
             + "</tbody></table>")
    used = Counter(c for _, _, c, *_ in images)
    def sheet(c) -> str:
        return f"content_id {c}, <code>{esc(content_uri.get(c, '?'))}</code>"

    if len(used) == 1:
        sheets = f"All {len(images)} are in one sheet: {sheet(next(iter(used)))}."
    else:
        sheets = "; ".join(f"{n} are in {sheet(c)}" for c, n in used.most_common()) + "."
    return f'<div class="figure mid">{"".join(out)}</div>', table, sheets
