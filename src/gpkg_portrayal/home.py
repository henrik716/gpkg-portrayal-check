"""The front page, docs/index.html: what the extension stores, shown on one drawn map and one lighthouse, the pages
of this site as cards, and where the work on #697 stands.

The map, the symbols and the sprite sheet are drawn here, by hand, in SVG: the GeoPackages from the code sprint
carry styles and symbols under their producers' licences, so none of their images is used. The style snippets are
those of 24-050 (Mapbox GL, written for this page) and of the pull requests that add the other encodings (#709
SLD/SE, #710 CartoSym-CSS and CartoSym-JSON), shortened.
"""

from __future__ import annotations

import html
import tomllib
from collections import Counter
from pathlib import Path

STATUS = Path(__file__).with_name("status.toml")
SPEC = "https://github.com/opengeospatial/geopackage"

CSS = """
.hero { display:grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 36px; align-items:center; margin: 8px 0 28px; }
@media (max-width: 900px) { .hero { grid-template-columns: 1fr; } }
.hero figure { margin:0; }
.hero .map svg text { fill:#1f2328; }
.hero .map svg { width:100%; height:auto; display:block; border-radius:12px; border:1px solid var(--line);
  box-shadow: 0 10px 30px rgba(0,0,0,.10); }
.eyebrow { font-size:12.5px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--accent); margin:0 0 8px; }
.hero h1 { font-size: 40px; line-height:1.12; margin: 0 0 14px; }
.hero .lead { font-size:16.5px; }
.ctas { display:flex; gap:10px; flex-wrap:wrap; margin-top:18px; }
.btn { display:inline-block; padding:9px 16px; border-radius:8px; font-weight:600; text-decoration:none; border:1px solid var(--line);
  background:var(--card); color:var(--fg); }
.btn.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
:root[data-theme="dark"] .btn.primary { color:#1f2328; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) .btn.primary { color:#1f2328; } }
.btn:hover { filter:brightness(1.05); color:inherit; } .btn.primary:hover { color:#fff; }
.callouts { list-style:none; padding:0; margin:12px 0 0; display:grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap:6px 18px; font-size:13.5px; }
.callouts li { display:flex; gap:8px; align-items:flex-start; }
.num { flex:none; display:inline-grid; place-items:center; width:20px; height:20px; border-radius:50%; background:var(--accent);
  color:#fff; font-size:11.5px; font-weight:600; margin-top:1px; }
:root[data-theme="dark"] .num { color:#1f2328; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) .num { color:#1f2328; } }
.section-title { font-size:21px; margin: 36px 0 4px; }
.section-lead { color:var(--muted); margin:0 0 14px; max-width:860px; }
.flow { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:14px; position:relative; }
@media (max-width: 1000px) { .flow { grid-template-columns: repeat(2, minmax(0,1fr)); } }
@media (max-width: 560px) { .flow { grid-template-columns: 1fr; } }
.step { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; display:flex; flex-direction:column; gap:8px; position:relative; }
.step:not(:last-child)::after { content:"→"; position:absolute; right:-13px; top:62px; color:var(--accent); font-weight:600; font-size:16px; }
@media (max-width: 1000px) { .step::after { display:none; } }
.step h3 { margin:0; font-size:15px; display:flex; gap:8px; align-items:center; }
.step .pic { background:var(--bg); border-radius:8px; height:120px; display:grid; place-items:center; overflow:hidden; }
.step .pic svg { max-width:100%; max-height:112px; }
.step p { margin:0; font-size:13.5px; }
.step .tables { font-size:12px; color:var(--muted); margin-top:auto; }
.step .tables a { color:var(--muted); }
.encodings { display:grid; grid-template-columns: minmax(0, 260px) minmax(0, 1fr); gap:18px; }
@media (max-width: 800px) { .encodings { grid-template-columns: 1fr; } }
.tabs { display:flex; flex-direction:column; gap:6px; }
.tabs button { font:inherit; font-size:14px; text-align:left; padding:8px 12px; border-radius:8px; border:1px solid var(--line);
  background:var(--card); color:var(--fg); cursor:pointer; }
.tabs button[aria-selected="true"] { background:var(--accent-bg); border-color:var(--accent); font-weight:600; }
.tabs .where { display:block; font-size:12px; font-weight:400; color:var(--muted); }
.code pre { margin:0; font-size:12.5px; line-height:1.5; min-height:260px; }
.code .c { color:var(--muted); }
.code .k { color:var(--accent); font-weight:600; }
.cards { display:grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap:14px; }
.tile { background:var(--card); border:1px solid var(--line); border-radius:10px; overflow:hidden; text-decoration:none; color:var(--fg);
  display:flex; flex-direction:column; }
.tile:hover { border-color:var(--accent); color:var(--fg); }
.tile .thumb { height:150px; background:var(--bg); border-bottom:1px solid var(--line); display:grid; place-items:center; padding:14px; overflow:hidden; }
.tile .thumb svg { width:100%; height:100%; }
.tile .thumb .stat { width:100%; } .stat .big { font-size:30px; font-weight:600; line-height:1.1; margin-bottom:6px; }
.stat .big small { font-size:13px; font-weight:400; color:var(--muted); } .t-label { font-size:12px; color:var(--muted); margin-top:4px; }
.tile .thumb pre { margin:0; font-size:11.5px; background:none; padding:0; width:100%; }
.tile .txt { padding:14px 16px 16px; }
.tile h3 { margin:0 0 6px; font-size:16px; color:var(--accent); }
.tile p { margin:0; font-size:13.5px; color:var(--muted); }
.status { display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:12px; margin-top:10px; }
@media (max-width: 900px) { .status { grid-template-columns: repeat(2, minmax(0,1fr)); } }
@media (max-width: 520px) { .status { grid-template-columns: 1fr; } }
.item697 { border:1px solid var(--line); border-radius:10px; padding:12px; background:var(--bg); display:flex; flex-direction:column; gap:8px; }
.item697 .head { display:flex; justify-content:space-between; align-items:center; font-size:13px; color:var(--muted); font-weight:600; }
.item697 p { margin:0; font-size:13.5px; }
.state { font-size:11.5px; font-weight:600; padding:1px 8px; border-radius:99px; border:1px solid var(--line); white-space:nowrap; }
.state.done { background:var(--card); color:var(--fg); }
.state.review { background:var(--accent-bg); color:var(--accent); border-color:var(--accent); }
.state.todo { background:transparent; color:var(--muted); border-style:dashed; }
.prs { display:flex; flex-direction:column; gap:4px; font-size:12.5px; }
.pr { display:flex; gap:6px; align-items:baseline; }
.pr .st { font-size:10.5px; font-weight:600; text-transform:uppercase; letter-spacing:.03em; min-width:48px; }
.pr .st.merged { color:var(--muted); } .pr .st.open { color:var(--accent); }
.progress { display:flex; height:8px; border-radius:99px; overflow:hidden; background:var(--line); margin:4px 0 0; }
.progress span { display:block; height:100%; }
.progress .m { background:var(--muted); } .progress .o { background:var(--accent); }
.twocol { display:grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); gap:14px; }
@media (max-width: 800px) { .twocol { grid-template-columns: 1fr; } }
.twocol .card { margin:0; }
"""

# Selecting a style encoding, and sending old links to requirements (index.html#<requirement>) to their new page.
SCRIPT = """<script>
(() => {
  const h = location.hash.slice(1);
  if (h && !document.getElementById(h)) location.replace("requirements.html#" + h);
  const tabs = [...document.querySelectorAll(".tabs button")], panes = [...document.querySelectorAll(".code pre")];
  const pick = (k) => {
    for (const t of tabs) t.setAttribute("aria-selected", String(t.dataset.k === k));
    for (const p of panes) p.hidden = p.dataset.k !== k;
  };
  for (const t of tabs) t.addEventListener("click", () => pick(t.dataset.k));
  if (tabs.length) pick(tabs[0].dataset.k);
})();
</script>"""


def esc(text) -> str:
    return html.escape(str(text), quote=True)


def load_status() -> dict:
    return tomllib.loads(STATUS.read_text(encoding="utf-8"))


# --- the drawings ---

# Symbols in a 24 x 24 box: the same drawings are the sprite sheet and the map's marks.
ICONS = {
    "lighthouse": (
        '<path d="M5 4 L1 2 M5 6 L1 7 M19 4 L23 2 M19 6 L23 7" stroke="#f2b705" stroke-width="1.6" stroke-linecap="round"/>'
        '<path d="M8.5 22 L9.6 8 H14.4 L15.5 22 Z" fill="#fff" stroke="#2b2b2b" stroke-width="1.2" stroke-linejoin="round"/>'
        '<path d="M9.2 12.5 H14.8 L15.1 16 H8.9 Z M8.6 19.5 H15.4 L15.5 22 H8.5 Z" fill="#d23b2f"/>'
        '<rect x="9.4" y="4.5" width="5.2" height="3.5" rx=".6" fill="#f2b705" stroke="#2b2b2b" stroke-width="1.1"/>'
        '<path d="M8.6 4.6 L12 1.8 L15.4 4.6 Z" fill="#2b2b2b"/>'),
    "church": (
        '<path d="M5 22 V12 L12 6 L19 12 V22 Z" fill="#fff" stroke="#2b2b2b" stroke-width="1.3" stroke-linejoin="round"/>'
        '<path d="M12 1.5 V6 M10 3.2 H14" stroke="#2b2b2b" stroke-width="1.4"/>'
        '<rect x="10.3" y="15.5" width="3.4" height="6.5" fill="#2b2b2b"/>'),
    "peak": '<path d="M2.5 21 L12 4 L21.5 21 Z" fill="#6b4f2a"/><path d="M9 9.4 L12 4 L15 9.4 L13 8.4 L12 9.6 L10.9 8.4 Z" fill="#fff"/>',
    "parking": ('<rect x="2.5" y="2.5" width="19" height="19" rx="3.5" fill="#2f6fb5"/>'
                '<path d="M9 18 V6.5 H13.2 A3.6 3.6 0 0 1 13.2 13.7 H9" fill="none" stroke="#fff" stroke-width="2.4"/>'),
    "harbour": ('<circle cx="12" cy="12" r="10" fill="#2f6fb5"/>'
                '<path d="M12 6 V18 M8.5 9 H15.5 M6.5 13 A5.5 5.5 0 0 0 17.5 13" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>'
                '<circle cx="12" cy="5.6" r="1.4" fill="none" stroke="#fff" stroke-width="1.4"/>'),
    "dot": '<circle cx="12" cy="12" r="5" fill="#2b2b2b" stroke="#fff" stroke-width="2"/>',
}
SPRITE = ["lighthouse", "church", "peak", "parking", "harbour", "dot"]  # three by two, 32 px cells


def defs() -> str:
    """One hidden SVG with the symbols, which every drawing on the page refers to with <use>."""
    symbols = "".join(f'<symbol id="i-{name}" viewBox="0 0 24 24">{body}</symbol>' for name, body in ICONS.items())
    return f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{symbols}</defs></svg>'


def icon(name: str, x: float, y: float, size: float = 24) -> str:
    return f'<use href="#i-{name}" x="{x}" y="{y}" width="{size}" height="{size}"/>'


def callout(n: int, x: float, y: float) -> str:
    return (f'<g class="callout"><circle cx="{x}" cy="{y}" r="11" fill="#b45309" stroke="#fff" stroke-width="2"/>'
            f'<text x="{x}" y="{y + 4}" text-anchor="middle" style="fill:#fff;font-size:12px;font-weight:600">{n}</text></g>')


HALO = 'paint-order="stroke" stroke="#fff" stroke-width="3" stroke-linejoin="round"'


def map_svg() -> str:
    """A small coastal map, drawn as the lighthouse rule and the rest of the style would draw it."""
    buildings = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#b9b0a2"/>' for x, y, w, h in [
        (372, 214, 14, 10), (392, 210, 10, 12), (408, 216, 16, 9), (378, 232, 12, 12), (396, 232, 9, 9),
        (412, 232, 14, 12), (430, 222, 10, 10), (364, 248, 12, 9), (384, 252, 15, 10), (406, 252, 10, 12),
        (428, 246, 12, 14), (446, 236, 10, 9), (352, 226, 9, 12)])
    shade = "".join(f'<path d="{d}" fill="#5a4a36" opacity=".2"/>' for d in [
        "M470 40 C 500 70 540 80 560 70 V 0 H 440 C 450 15 460 28 470 40 Z",
        "M480 120 C 500 150 520 180 560 190 V 120 C 530 125 505 118 480 120 Z",
        "M300 330 C 330 300 380 300 420 320 C 450 335 470 360 480 380 H 300 Z"])
    return f"""<svg viewBox="0 0 560 380" role="img" aria-labelledby="map-title">
<title id="map-title">A drawn map: coast, a lighthouse with its label, a town, roads, a river and hillshade, with five numbered callouts</title>
<rect width="560" height="380" fill="#efeadf"/>
<path d="M175 380 C 200 330 260 300 330 300 C 300 270 240 260 210 230 Z" fill="#d3e2c3"/>
<path d="M455 110 C 480 90 520 95 535 120 C 545 145 515 165 485 155 C 465 148 445 130 455 110 Z" fill="#d3e2c3"/>
<path d="M300 380 C 320 350 360 345 380 380 Z" fill="#d3e2c3"/>
{shade}
<path d="M0 0 H330 C 310 40 275 62 250 92 C 225 122 190 118 172 146 C 160 166 140 196 100 214 C 70 228 30 238 0 262 Z" fill="#b8d6ea"/>
<path d="M330 0 C 310 40 275 62 250 92 C 225 122 190 118 172 146 C 160 166 140 196 100 214 C 70 228 30 238 0 262" fill="none" stroke="#8fbcd9" stroke-width="1.5"/>
<path d="M560 150 C 520 150 500 130 470 140 C 440 150 420 120 380 110 C 340 100 300 96 262 84" fill="none" stroke="#8fbcd9" stroke-width="3" stroke-linecap="round"/>
<path d="M560 318 C 520 300 470 290 430 262 C 400 242 360 232 320 214 C 280 196 230 186 196 164" fill="none" stroke="#9c6428" stroke-width="9" stroke-linecap="round"/>
<path d="M560 318 C 520 300 470 290 430 262 C 400 242 360 232 320 214 C 280 196 230 186 196 164" fill="none" stroke="#f4c86a" stroke-width="6" stroke-linecap="round"/>
<g fill="none" stroke-linecap="round"><path d="M398 205 C 400 170 420 150 440 130 M330 300 C 345 275 360 255 378 240 M420 240 C 450 250 480 240 520 230" stroke="#c9c0b0" stroke-width="5"/>
<path d="M398 205 C 400 170 420 150 440 130 M330 300 C 345 275 360 255 378 240 M420 240 C 450 250 480 240 520 230" stroke="#fff" stroke-width="3"/></g>
{buildings}
{icon("church", 418, 196, 18)}{icon("peak", 498, 118, 18)}{icon("parking", 340, 196, 16)}
{icon("lighthouse", 160, 132, 30)}
<text x="196" y="154" style="font-size:12px" {HALO}>Skjærvik fyr</text>
<text x="398" y="286" text-anchor="middle" style="font-size:16px;font-weight:600" {HALO}>Skjærvik</text>
<text x="92" y="92" style="font-size:13px;font-style:italic;fill:#3c6f95;letter-spacing:.12em">Ytrefjorden</text>
<text x="507" y="146" text-anchor="middle" style="font-size:10.5px;font-style:italic" {HALO}>Varden 412</text>
{callout(1, 520, 44)}{callout(2, 458, 210)}{callout(3, 146, 128)}{callout(4, 296, 139)}{callout(5, 500, 310)}
</svg>"""


def sprite_svg() -> str:
    cells = "".join(icon(name, 4 + 32 * (i % 3), 4 + 32 * (i // 3)) for i, name in enumerate(SPRITE))
    return f"""<svg viewBox="-6 -6 150 92" role="img" aria-label="A sprite sheet of six symbols; the lighthouse's rectangle is marked">
<defs><pattern id="checker" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="var(--card)"/>
<rect width="4" height="4" fill="var(--line)" opacity=".6"/><rect x="4" y="4" width="4" height="4" fill="var(--line)" opacity=".6"/></pattern></defs>
<rect width="96" height="64" fill="url(#checker)" stroke="var(--line)"/>{cells}
<rect x="0" y="0" width="32" height="32" fill="none" stroke="var(--accent)" stroke-width="2" stroke-dasharray="4 2"/>
<text x="100" y="12" class="mono small" style="font-size:9px">x 0, y 0</text>
<text x="100" y="24" class="mono small" style="font-size:9px">32 × 32</text>
<text x="100" y="58" class="small muted" style="font-size:9px">sheet.png</text>
</svg>"""


def data_svg() -> str:
    rows = [("hillshade3395", "tiles"), ("cultural", "vector-tiles"), ("physical", "vector-tiles")]
    text = "".join(f'<text x="8" y="{38 + 18 * i}" class="mono" style="font-size:9.5px">{esc(a)}</text>'
                   f'<text x="98" y="{38 + 18 * i}" class="mono muted" style="font-size:9.5px">{esc(b)}</text>'
                   for i, (a, b) in enumerate(rows))
    return f"""<svg viewBox="0 0 170 96" role="img" aria-label="Three rows of gpkg_contents">
<rect x="1" y="1" width="168" height="94" rx="6" class="box"/><text x="8" y="17" class="mono bold" style="font-size:10px">gpkg_contents</text>
<line x1="1" y1="24" x2="169" y2="24" class="sep"/>{text}
<rect x="4" y="44" width="162" height="17" rx="3" fill="var(--accent)" opacity=".14"/></svg>"""


def class_svg() -> str:
    return """<svg viewBox="0 0 180 100" role="img" aria-label="The style and the data tied to one GeoDataClass">
<rect x="2" y="6" width="62" height="26" rx="5" class="box"/><text x="33" y="23" text-anchor="middle" class="mono" style="font-size:9.5px">cultural</text>
<rect x="116" y="6" width="62" height="26" rx="5" class="box"/><text x="147" y="23" text-anchor="middle" class="mono" style="font-size:9.5px">style 1</text>
<path d="M33 32 C 33 52 60 62 78 66 M147 32 C 147 52 120 62 102 66" class="edge loose"/>
<rect x="28" y="62" width="124" height="30" rx="15" fill="var(--accent-bg)" stroke="var(--accent)"/>
<text x="90" y="75" text-anchor="middle" class="small muted" style="font-size:8.5px">GeoDataClass</text>
<text x="90" y="87" text-anchor="middle" class="mono" style="font-size:9px">…/rbt-cultural</text></svg>"""


def style_svg() -> str:
    lines = [("utility_point", "k"), ("[subclass = 'lighthouse']", ""), ("{ marker: lighthouse", ""), ("  label: name }", "")]
    text = "".join(f'<text x="10" y="{40 + 13 * i}" class="mono" style="font-size:9px{";fill:var(--accent);font-weight:600" if c else ""}">'
                   f"{esc(t)}</text>" for i, (t, c) in enumerate(lines))
    return f"""<svg viewBox="0 0 170 100" role="img" aria-label="A style sheet with the lighthouse rule">
<rect x="1" y="1" width="168" height="98" rx="6" class="box"/>
<text x="10" y="18" class="small muted" style="font-size:9px">gpkgext_stylesheets · CartoSym-CSS</text>
<line x1="1" y1="25" x2="169" y2="25" class="sep"/>{text}</svg>"""


def font_svg() -> str:
    return """<svg viewBox="0 0 170 96" role="img" aria-label="The font a label is set in">
<text x="10" y="60" style="font-size:52px;font-weight:600;font-family:'Noto Sans','IBM Plex Sans',sans-serif">Aa</text>
<text x="96" y="40" class="small" style="font-size:10px">Noto Sans</text>
<text x="96" y="54" class="mono muted" style="font-size:9px">font: .ttf</text>
<text x="96" y="66" class="mono muted" style="font-size:9px">glyphs: .zip</text>
<text x="10" y="86" class="small muted" style="font-size:9.5px">Skjærvik fyr</text></svg>"""


# --- the style rule in four encodings ---

ENCODINGS = [
    ("mapbox", "Mapbox GL", "in 24-050 now; layer written for this page", """{
  "id": "lighthouses", "type": "symbol",
  "source": "cultural",
  <span class="k">"source-layer": "utility_point"</span>,
  "filter": ["==", ["get", "subclass"], "lighthouse"],
  "layout": {
    "icon-image": "lighthouse",
    "icon-anchor": "bottom",
    "text-field": ["get", "name"],
    "text-font": ["Noto Sans Regular"],
    "text-size": 11, "text-anchor": "left"
  }
}"""),
    ("cscss", "CartoSym-CSS", "proposed in #710", """<span class="k">.geoDataClass 'https://www.opengis.net/def/geodataclass/NSG/0/rbt-cultural'</span>

<span class="c">// gpkgext_vt_layers.name of a layer in the cultural vector tiles</span>
utility_point[subclass = 'lighthouse']
{
   marker: { elements: [
      Image { image: { id: 'lighthouse' }; hotSpot: 50 pc 100 pc } <span class="c">// gpkgext_symbols.symbol</span>
   ] };
   label: { elements: [
      Text { text: name; position: 36 -36; alignment: left middle;
             font: { face: 'Noto Sans'; size: 11; color: black } }
   ] };
}"""),
    ("csjson", "CartoSym-JSON", "proposed in #710", """{
   "selector": { "op": "and", "args": [
      { "op": "=", "args": [ { "sysId": "featureType.id" }, <span class="k">"utility_point"</span> ] },
      { "op": "=", "args": [ { "property": "subclass" }, "lighthouse" ] }
   ] },
   "symbolizer": {
      "marker": { "elements": [
         { "type": "Image", "image": { "id": "lighthouse" },
           "hotSpot": [ { "pc": 50 }, { "pc": 100 } ] }
      ] },
      "label": { "elements": [
         { "type": "Text", "text": { "property": "name" },
           "font": { "face": "Noto Sans", "size": 11, "color": "black" } }
      ] }
   }
}"""),
    ("sld", "SLD/SE 1.1", "proposed in #709", """&lt;se:FeatureTypeStyle&gt;
   <span class="k">&lt;se:FeatureTypeName&gt;utility_point&lt;/se:FeatureTypeName&gt;</span>
   &lt;se:Rule&gt;
      &lt;ogc:Filter&gt; … subclass = lighthouse … &lt;/ogc:Filter&gt;
      &lt;se:PointSymbolizer&gt;&lt;se:Graphic&gt;&lt;se:ExternalGraphic&gt;
         <span class="c">&lt;!-- gpkgext_symbols.symbol --&gt;</span>
         &lt;se:OnlineResource xlink:type="simple" xlink:href="lighthouse"/&gt;
         &lt;se:Format&gt;image/png&lt;/se:Format&gt;
      &lt;/se:ExternalGraphic&gt;&lt;/se:Graphic&gt;&lt;/se:PointSymbolizer&gt;
      &lt;se:TextSymbolizer&gt;
         &lt;se:Label&gt;&lt;ogc:PropertyName&gt;name&lt;/ogc:PropertyName&gt;&lt;/se:Label&gt;
         &lt;se:Font&gt;&lt;se:SvgParameter name="font-family"&gt;Noto Sans&lt;/se:SvgParameter&gt;&lt;/se:Font&gt;
      &lt;/se:TextSymbolizer&gt;
   &lt;/se:Rule&gt;
&lt;/se:FeatureTypeStyle&gt;"""),
]


def encodings() -> str:
    tabs = "".join(f'<button type="button" role="tab" data-k="{k}">{esc(name)}<span class="where">{esc(where)}</span></button>'
                   for k, name, where, _ in ENCODINGS)
    panes = "".join(f'<pre data-k="{k}" role="tabpanel">{code}</pre>' for k, _, _, code in ENCODINGS)
    return (f'<div class="encodings"><div class="tabs" role="tablist" aria-label="Style encoding">{tabs}</div>'
            f'<div class="code">{panes}</div></div>')


# --- thumbnails for the cards, from the same data as the pages ---

def glance_thumb(rows: list[dict]) -> str:
    """One line per requirement: its open findings as blocks and its 24-010 results as dots."""
    out, y, right = [], 4, 0
    dots_at = 8 + 11 * max((len(r["findings"]) for r in rows), default=0) + 10
    for r in rows:
        x = 4
        for category, *_ in r["findings"]:
            out.append(f'<rect x="{x}" y="{y}" width="9" height="9" rx="2" fill="var(--cat-{category})"/>')
            x += 11
        x = dots_at
        for result, _, stand_in in r["results"]:
            fill = "none" if stand_in else f"var(--o-{result})"
            out.append(f'<circle cx="{x + 4.5}" cy="{y + 4.5}" r="4" fill="{fill}" stroke="var(--o-{result})" stroke-width="1.5"/>')
            x += 11
        right = max(right, x)
        y += 13
    return f'<svg viewBox="0 0 {right + 4} {y + 2}" aria-hidden="true">{"".join(out)}</svg>'


def stack(counts: Counter, order: list[str], var: str) -> str:
    total = sum(counts.values()) or 1
    return '<div class="stack" style="height:16px">' + "".join(
        f'<span style="width:{100 * counts[k] / total:.2f}%;background:var(--{var}{k})"></span>'
        for k in order if counts[k]) + "</div>"


def examples_thumb(groups: list[tuple[str, Counter]], order: list[str]) -> str:
    total = sum(sum(c.values()) for _, c in groups)
    widest = max(sum(c.values()) for _, c in groups) or 1
    rows = "".join(f'<div class="t-label">{esc(name)} <b>{sum(c.values())}</b></div>'
                   f'<div style="width:{100 * sum(c.values()) / widest:.0f}%">{stack(c, order, "o-")}</div>'
                   for name, c in groups)
    return f'<div class="stat"><div class="big">{total}<small> results</small></div>{rows}</div>'


def findings_thumb(counts: Counter, order: list[str]) -> str:
    legend = " · ".join(f"{counts[k]} {k}" for k in order if counts[k])
    return (f'<div class="stat"><div class="big">{sum(counts.values())}<small> open findings</small></div>'
            f'{stack(counts, order, "cat-")}<div class="t-label">{esc(legend)}</div></div>')


def tile(href: str, title: str, text: str, thumb: str) -> str:
    return (f'<a class="tile" href="{href}"><div class="thumb">{thumb}</div>'
            f'<div class="txt"><h3>{esc(title)}</h3><p>{text}</p></div></a>')


# --- where things stand ---

def status_card(status: dict) -> str:
    prs = {p["n"]: p for p in status["pr"]}
    labels = {"done": "done", "review": "in review", "todo": "not started"}
    items = []
    for item in status["item"]:
        lines = "".join(
            f'<div class="pr"><span class="st {prs[n]["state"]}">{prs[n]["state"]}</span>'
            f'<span><a href="{SPEC}/pull/{n}">#{n}</a> {esc(prs[n]["title"])}</span></div>' for n in item["prs"])
        states = Counter(prs[n]["state"] for n in item["prs"])
        bar = ""
        if item["prs"]:
            total = len(item["prs"])
            bar = (f'<div class="progress" title="{states["merged"]} of {total} merged">'
                   f'<span class="m" style="width:{100 * states["merged"] / total:.0f}%"></span>'
                   f'<span class="o" style="width:{100 * states["open"] / total:.0f}%"></span></div>')
        note = f'<p class="note">{esc(item["note"])}</p>' if item.get("note") else ""
        items.append(f'<div class="item697"><div class="head"><span>Item {item["n"]}</span>'
                     f'<span class="state {item["state"]}">{labels[item["state"]]}</span></div>'
                     f'<p>{esc(item["ask"])}</p>{bar}<div class="prs">{lines or "<span class=none>Nothing yet.</span>"}</div>{note}</div>')
    merged = sum(p["state"] == "merged" for p in status["pr"])
    opened = sum(p["state"] == "open" for p in status["pr"])
    return (f'<section class="card" id="status"><h2>Where #697 stands</h2>'
            f'<p class="note">The four items of <a href="{SPEC}/issues/697">opengeospatial/geopackage#697</a>, what the '
            f"GeoPackage SWG believes is left before asking for an OAB review, and the pull requests for each: "
            f"{merged} merged, {opened} open, as of {esc(status['as_of'])}.</p>"
            f'<div class="status">{"".join(items)}</div></section>')


def beyond_card(status: dict) -> str:
    items = "".join(f"<li>{esc(b['text'])}</li>" for b in status["beyond"])
    return (f'<section class="card notyet"><h2>Not built yet</h2><p class="note">What this work will add beyond #697:</p>'
            f'<ul>{items}</ul><p class="note">Until then, the evidence on these pages is the validator, its test cases '
            "and the code-sprint tables.</p></section>")
