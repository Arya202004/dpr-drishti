import{b as c,c as p,h as l,n as i}from"./chunk-ZP2NPRKJ.js";var t=c(p());var o=new Map,s=new Set,d=()=>s.forEach(r=>r());async function v(r){o.set(r,{loading:!0}),d();try{o.set(r,{data:await l.get(`/api/v2/reviews/${r}/corridor`),loading:!1})}catch(e){o.set(r,{error:e,loading:!1})}d()}function h(r){(0,t.useEffect)(()=>{r&&!o.has(r)&&v(r)},[r]);let e=(0,t.useSyncExternalStore)(a=>(s.add(a),()=>s.delete(a)),()=>o.get(r));return{data:e?.data||null,error:e?.error||null,loading:!e||e.loading}}var f=["line","map","3d","sheet"],g=["oblique","driver","overhead","section"];function b(r){let e=r.query||{},a=e.ch!=null&&e.ch!==""&&!Number.isNaN(Number(e.ch))?Number(e.ch):null;return{view:f.includes(e.view)?e.view:"line",sel:e.sel||null,ch:a,axis:e.axis==="existing"?"existing":"design",win:[100,250,500].includes(Number(e.w))?Number(e.w):250,vp:g.includes(e.vp)?e.vp:"oblique",all:e.all==="1"}}function w(r,e={}){i({sel:r?r.id:null,ch:r&&r.m!=null?r.m:null,...e})}function k(r,{replace:e=!0}={}){i({ch:Math.round(r)},{replace:e})}function y(r,e={}){let a=new URLSearchParams(Object.entries(e).filter(([,n])=>n!=null&&n!=="")).toString();return`/reviews/${r}/corridor${a?`?${a}`:""}`}var m=String.raw`
/* ---- shared */
.cor { display: flex; flex-direction: column; gap: var(--s-3); }
.cor-toolbar { display: flex; align-items: center; gap: var(--s-3); flex-wrap: wrap; min-height: 36px; }
.cor-panel { background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: var(--s-3) var(--s-4); }
.cor-h2 { font-size: var(--fs-16); font-weight: var(--w-strong); margin: 0; color: var(--ink); }
.cor-h3 { font-size: var(--fs-16); font-weight: var(--w-strong); margin: 0 0 var(--s-2); color: var(--ink); display: flex; align-items: baseline; gap: var(--s-2); }
.cor-meta { font-size: var(--fs-13); color: var(--muted); }
.cor-kicker { font-size: var(--fs-12); font-weight: var(--w-strong); letter-spacing: .04em; text-transform: uppercase; color: var(--muted); margin-bottom: var(--s-1); }
.cor-empty { padding: var(--s-5); color: var(--ink-2); font-size: var(--fs-14); }
.cor-ch { font-family: var(--font-mono); font-size: .93em; white-space: nowrap; }
.cor-ch--strong { font-weight: var(--w-strong); }
.cor-ch--diff { color: var(--review); font-weight: var(--w-strong); }
.cor-km { font-weight: var(--w-strong); }
.cor-check { display: inline-flex; align-items: center; gap: 6px; font-size: var(--fs-14); color: var(--ink-2); white-space: nowrap; cursor: pointer; }
.cor-check input { width: 16px; height: 16px; accent-color: var(--ink-2); margin: 0; }
.cor-lens { display: flex; align-items: baseline; gap: var(--s-2); flex-wrap: wrap; font-size: var(--fs-14); color: var(--ink-2);
  background: var(--accent-tint); border-left: 3px solid var(--accent); padding: var(--s-2) var(--s-3); border-radius: var(--radius-sm); }

.cor-seg { display: inline-flex; border: 1px solid var(--control); border-radius: var(--radius-sm); overflow: hidden; flex: none; }
.cor-seg button { font: inherit; font-size: var(--fs-14); padding: 0 var(--s-3); height: 34px; border: 0; border-right: 1px solid var(--control);
  background: var(--surface); color: var(--ink-2); cursor: pointer; white-space: nowrap; }
.cor-seg button:last-child { border-right: 0; }
.cor-seg button[aria-checked="true"] { background: var(--ink); color: var(--surface); font-weight: var(--w-strong); }
.cor-seg button:focus-visible { box-shadow: inset var(--focus); outline: none; }
.cor-seg--sm button { height: 28px; font-size: var(--fs-13); padding: 0 var(--s-2); }
.cor-seg__n { margin-left: 6px; font-weight: var(--w-strong); font-variant-numeric: tabular-nums; }

.cor-sym { display: inline-flex; align-items: center; justify-content: center; min-width: 17px; height: 17px; padding: 0 2px; border-radius: 3px;
  font-size: 11.5px; font-weight: 700; line-height: 1; flex: none; }
.cor-sym--ok { color: var(--ok); font-size: 13px; }
.cor-sym--diff { color: var(--on-accent); background: var(--review); }
.cor-sym--na { color: var(--muted); border: 1.5px solid var(--muted); background: var(--surface); }
.cor-state { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; font-size: var(--fs-14); }
.cor-state--ok { color: var(--muted); }
.cor-grade { flex: none; vertical-align: -1px; }
.cor-grade--critical { fill: var(--critical); } .cor-grade--major { fill: var(--major); }
.cor-grade--minor { fill: var(--minor); } .cor-grade--advisory { fill: var(--advisory); }
.cor-obs { display: inline-flex; align-items: center; gap: 4px; margin-right: var(--s-2); }

.cor-goto { display: flex; align-items: center; gap: var(--s-2); margin-left: auto; flex-wrap: wrap; }
.cor-goto__form { display: flex; align-items: center; gap: var(--s-2); position: relative; }
.cor-goto__l { font-size: var(--fs-12); font-weight: var(--w-strong); letter-spacing: .05em; text-transform: uppercase; color: var(--muted); }
.cor-goto__in { width: 110px; height: 34px; font-family: var(--font-mono); }
.cor-goto__err { position: absolute; top: 38px; right: 0; width: 320px; font-size: var(--fs-13); color: var(--danger); background: var(--surface); z-index: 5; }

.cor-below { display: grid; grid-template-columns: minmax(0, 2fr) minmax(320px, 1fr); gap: var(--s-4); align-items: start; }
.cor-main__h { margin-bottom: var(--s-2); }
.cor-side { position: sticky; top: calc(var(--navbar-h) + var(--s-2)); }
.cor-closeup { margin: var(--s-3) 0; border: 1px solid var(--line); }
.cor-closeup__foot { display: flex; justify-content: space-between; padding: var(--s-1) var(--s-2); font-size: var(--fs-13); }

/* ---- structure card */
.cor-card__title { font-size: var(--fs-20); font-weight: var(--w-strong); margin: 0 0 var(--s-2); line-height: var(--lh-tight); }
.cor-card--compact .cor-card__title { font-size: var(--fs-16); margin-bottom: var(--s-1); }
.cor-card__state { margin-bottom: var(--s-1); }
.cor-card__meta { font-size: var(--fs-13); color: var(--muted); margin-bottom: var(--s-2); }
.cor-card__line { display: flex; flex-wrap: wrap; align-items: baseline; gap: var(--s-1) var(--s-2); font-size: var(--fs-14); margin-top: var(--s-2); }
.cor-card__lbl { color: var(--muted); font-size: var(--fs-13); }
.cor-src { width: 100%; border-collapse: collapse; font-size: var(--fs-14); margin: var(--s-2) 0; }
.cor-src th, .cor-src td { padding: 6px var(--s-2) 6px 0; border-bottom: 1px solid var(--line); text-align: left; vertical-align: baseline; }
.cor-src th { font-weight: var(--w-regular); color: var(--muted); width: 56px; }
.cor-src__note { color: var(--review); font-size: var(--fs-13); white-space: nowrap; }
.cor-src__ref { text-align: right !important; }

/* ---- Line Diagram */
.ld { padding-bottom: var(--s-2); }
.ld-head { display: flex; align-items: center; gap: var(--s-3); flex-wrap: wrap; margin-bottom: var(--s-3); }
.ld-tracks { display: flex; gap: var(--s-3); flex-wrap: wrap; border: 0; padding: 0; margin: 0 0 0 auto; }
.ld-zoom { display: flex; gap: var(--s-1); }
.ld-zoom .btn-sm { min-width: 32px; justify-content: center; }
.ld-plot { position: relative; width: 100%; }
.ld-svg { position: absolute; inset: 0; display: block; touch-action: none; cursor: grab; outline: none; }
.ld-svg:focus-visible { box-shadow: var(--focus); }
.ld-label { position: absolute; left: 0; width: 196px; display: flex; flex-direction: column; font-size: var(--fs-12); color: var(--muted); line-height: 1.3; pointer-events: none; }
.ld-label strong { font-size: var(--fs-13); color: var(--ink-2); font-weight: var(--w-strong); }
.ld-label .source-ref { pointer-events: auto; align-self: flex-start; font-size: var(--fs-12); }
.ld-stretch-label { position: absolute; transform: translateX(-50%); font-size: var(--fs-12); color: var(--muted); white-space: nowrap; }
.ld-stretch-label .source-ref { font-size: var(--fs-12); }
.ld-over__bg { fill: var(--surface-2); stroke: var(--line); cursor: pointer; }
.ld-over__diff { stroke: var(--review); stroke-width: 2; }
.ld-over__frame { fill: none; stroke: var(--accent); stroke-width: 2; pointer-events: none; }
.ld-hatch { fill: url(#ld-hatch); stroke: var(--control); stroke-width: .8; pointer-events: none; }
#ld-hatch line { stroke: var(--line-strong); stroke-width: 1.4; }
.ld-sep { stroke: var(--line); }
.ld-tick { stroke: var(--control); }
.ld-tick-t { font-size: 11px; fill: var(--muted); }
.ld-km { font-family: var(--font-mono); font-size: 12px; fill: var(--ink); }
.ld-band rect { fill: var(--page); stroke: var(--control); stroke-width: .8; cursor: pointer; }
.ld-band.is-on rect { fill: var(--accent-tint); }
.ld-band text { font-size: 12px; fill: var(--ink); pointer-events: none; }
.ld-lane { stroke: var(--line); }
.ld-lane-t { font-size: 11px; fill: var(--muted); }
.ld-glyph { cursor: pointer; outline: none; }
.ld-hit { fill: transparent; }
.ld-shape { fill: var(--ink-2); stroke: var(--ink-2); }
.ld-shape--arch { fill: none; stroke-width: 2.2; }
.ld-glyph--diff .ld-shape { fill: var(--review); stroke: var(--review); }
.ld-glyph--diff .ld-shape--arch { fill: none; }
.ld-glyph--na .ld-shape { fill: var(--surface); stroke-dasharray: 2 2; }
.ld-glyph--na .ld-shape--arch { fill: none; }
.ld-glyph--dashed .ld-shape { stroke-dasharray: 2 2; fill: var(--surface); }
.ld-glyph:focus-visible .ld-hit { stroke: var(--accent); stroke-width: 2; }
.ld-ring { fill: none; stroke: var(--accent); stroke-width: 2.5; }
.ld-sym rect { fill: var(--review); }
.ld-sym text { fill: var(--on-accent); font-size: 10.5px; font-weight: 700; }
.ld-sym--na rect { fill: var(--surface); stroke: var(--muted); stroke-width: 1.2; }
.ld-sym--na text { fill: var(--muted); }
.ld-cls { font-size: 10px; fill: var(--muted); }
.ld-deco { pointer-events: none; }
.ld-group { cursor: zoom-in; outline: none; }
.ld-group__box { fill: var(--surface); stroke: var(--ink-2); }
.ld-group--diff .ld-group__box { stroke: var(--review); stroke-width: 1.6; }
.ld-group text { font-size: 10.5px; font-weight: 700; fill: var(--ink); }
.ld-group:focus-visible .ld-hit { stroke: var(--accent); stroke-width: 2; }
.ld-grade--critical { fill: var(--critical); } .ld-grade--major { fill: var(--major); }
.ld-grade--minor { fill: var(--minor); } .ld-grade--advisory { fill: var(--advisory); }
.ld-obs-link { position: absolute; font-size: var(--fs-12); line-height: 18px; }
.ld-sheet rect { fill: var(--surface); stroke: var(--control); stroke-width: .8; cursor: pointer; }
.ld-sheet text { font-size: 11px; fill: var(--ink); pointer-events: none; }
.ld-land rect { fill: var(--ok-tint); stroke: var(--ok); stroke-width: .6; }
.ld-land rect.is-missing { fill: var(--surface); stroke-dasharray: 3 2; stroke: var(--control); }
.ld-land text { font-size: 11px; fill: var(--ink); }
.ld-signs rect, .ld-signs circle { fill: var(--ink-2); }
.ld-cursor line { stroke: var(--accent); stroke-width: 1.5; }
.ld-cursor rect { fill: var(--accent); }
.ld-cursor text { fill: var(--on-accent); font-size: 11.5px; font-weight: 600; }
.ld-tip { position: absolute; z-index: 20; width: 330px; background: var(--surface); border: 1px solid var(--line-strong); box-shadow: var(--shadow-float);
  padding: var(--s-2) var(--s-3); pointer-events: none; animation: fade-in var(--t-fast) var(--ease); }
.ld-legend { display: flex; align-items: center; flex-wrap: wrap; gap: var(--s-1) var(--s-4); border-top: 1px solid var(--line); padding-top: var(--s-2); margin-top: var(--s-1); font-size: var(--fs-13); color: var(--ink-2); }
.ld-legend > span { display: inline-flex; align-items: center; gap: 6px; }
.ld-legend__sep { color: var(--line-strong); }
.ld-legend__links { margin-left: auto; }
.ld-shape-legend { fill: var(--ink-2); }
.ld-arch-legend { fill: none; stroke: var(--ink-2); stroke-width: 2; }
.ld-table { margin-top: var(--s-2); max-height: 320px; }

/* ---- Corridor Map */
.cm-bar { display: flex; align-items: center; gap: var(--s-3); flex-wrap: wrap; margin-bottom: var(--s-2); }
.cm-bar .ld-tracks { margin: 0; }
.cm-diff { margin-left: auto; }
.cm-map { position: relative; background: var(--surface-2); border: 1px solid var(--line); }
.cm-foot { display: flex; justify-content: space-between; align-items: baseline; gap: var(--s-3); font-size: var(--fs-13); color: var(--muted); padding-top: var(--s-2); }
.cm-unplaced { margin: var(--s-2) 0 0; padding-left: var(--s-4); font-size: var(--fs-14); max-height: 240px; overflow: auto; }
.cm-tip { z-index: 1000; }
.cm-icon { background: none; border: 0; }
.cm-m, .cm-o { position: relative; display: block; width: 24px; height: 24px; border-radius: 50%; background: rgba(255, 255, 255, .92); box-shadow: 0 0 0 1px var(--line-strong); }
.cm-m svg { fill: var(--ink-2); stroke: var(--ink-2); }
.cm-m--diff svg { fill: var(--review); stroke: var(--review); }
.cm-m--na svg { fill: var(--surface); stroke-dasharray: 2 2; }
.cm-m.is-selected { box-shadow: 0 0 0 3px var(--accent); }
.cm-sym { position: absolute; right: -8px; top: -8px; min-width: 14px; height: 14px; border-radius: 2px; font-size: 10px; font-weight: 700; line-height: 14px; text-align: center; }
.cm-sym--diff { background: var(--review); color: var(--on-accent); }
.cm-sym--na { background: var(--surface); color: var(--muted); border: 1px solid var(--muted); }
.cm-o--critical svg { fill: var(--critical); } .cm-o--major svg { fill: var(--major); }
.cm-o--minor svg { fill: var(--minor); } .cm-o--advisory svg { fill: var(--advisory); }
.cm-cluster-icon { background: none; border: 0; }
.cm-cluster { display: flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 4px; background: var(--surface);
  border: 1.5px solid var(--ink-2); font-size: 12px; font-weight: 700; color: var(--ink); }
.cm-cluster--diff { border-color: var(--review); }
.cm-km span { display: inline-block; transform: translate(6px, -18px); font-family: var(--font-mono); font-size: 12px; color: var(--ink);
  background: rgba(255, 255, 255, .85); padding: 0 3px; white-space: nowrap; }
.cm-zoomed-out .cm-km span { display: none; }
.cm-sheet span { display: inline-block; transform: translate(-50%, 8px); font-size: 11px; background: var(--surface); border: 1px solid var(--control); padding: 0 3px; white-space: nowrap; }
.cm-map .leaflet-marker-icon:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }

/* ---- 3D view */
.r3-head { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--s-4); margin-bottom: var(--s-2); }
.r3-title { font-size: var(--fs-20); }
.r3-sub { margin: var(--s-1) 0 0; font-size: var(--fs-14); color: var(--ink-2); display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.r3-links { display: flex; gap: var(--s-3); white-space: nowrap; }
.r3-stage { position: relative; height: 520px; background: #F7F8F9; overflow: hidden; }
.r3-canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.r3-leaders { position: absolute; inset: 0; pointer-events: none; }
.r3-leaders line { stroke: var(--line-strong); stroke-width: 1; }
.r3-leaders circle { fill: var(--ink-2); }
.r3-leaders .is-ghost { stroke: var(--review); fill: var(--review); }
.r3-call { position: absolute; background: var(--surface); border: 1px solid var(--line); padding: 3px 8px; font-size: var(--fs-13); line-height: 1.35; box-sizing: border-box; }
.r3-call.is-sel { border: 1.5px solid var(--accent); }
.r3-call--ghost { border: 1.5px dashed var(--review); }
.r3-call--ghost .r3-call__t { color: var(--review); }
.r3-call--obs { display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; }
.r3-call__ot { overflow: hidden; text-overflow: ellipsis; color: var(--ink); }
.r3-call__t { display: block; font: inherit; font-weight: var(--w-strong); color: var(--ink); background: none; border: 0; padding: 0; text-align: left; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
button.r3-call__t:hover { text-decoration: underline; }
.r3-call__s { color: var(--ink-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.r3-call__s .source-ref { font-size: var(--fs-12); }
.r3-legend { display: flex; flex-wrap: wrap; gap: var(--s-1) var(--s-4); font-size: var(--fs-13); color: var(--ink-2); padding-top: var(--s-2); align-items: center; }
.r3-legend > span { display: inline-flex; align-items: center; gap: 6px; }
.r3-legend__src { margin-left: auto; }
.r3-sw { display: inline-block; width: 14px; height: 10px; }
.r3-sw--cw { background: #3E4349; } .r3-sw--ps { background: #7E868E; } .r3-sw--es { background: #CDBB98; } .r3-sw--fp { background: #DAD5C8; }
.r3-dash { display: inline-block; width: 22px; border-top: 1.5px dashed var(--ink-2); }
.r3-ghost { display: inline-block; width: 12px; height: 10px; border: 1.5px dashed var(--review); }
.r3-notes { margin: var(--s-1) 0 0; }
.r3-cards { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: var(--s-4); align-items: start; }
.r3-card__ref { margin-left: auto; font-weight: var(--w-regular); }
.r3-cu-state { display: inline-flex; gap: 6px; align-items: center; font-size: var(--fs-13); font-weight: var(--w-regular); color: var(--ink-2); }
.r3-closeup { position: relative; background: #F7F8F9; }
.r3-tag { position: absolute; background: var(--surface); border: 1px solid var(--line-strong); font-size: var(--fs-12); padding: 1px 5px; white-space: nowrap; font-family: var(--font-mono); }
.r3-tag--ghost { border: 1.5px dashed var(--review); color: var(--review); }
.r3-xs text { font-size: 11px; fill: var(--ink); }
.r3-xs__f { font-weight: 600; }
.r3-xs__prow line { stroke: var(--ink-2); stroke-dasharray: 3 3; }
.r3-xs__emb { fill: #E6DDCB; }
.r3-xs__p--carriageway { fill: #3E4349; } .r3-xs__p--paved { fill: #7E868E; } .r3-xs__p--earthen { fill: #CDBB98; }
.r3-xs__p--footpath { fill: #DAD5C8; } .r3-xs__p--median { fill: #9FA6AD; }
.r3-xs__note { margin: var(--s-2) 0 0; }
.r3-list { width: 100%; border-collapse: collapse; font-size: var(--fs-14); }
.r3-list td { padding: 5px var(--s-2) 5px 0; border-bottom: 1px solid var(--line); vertical-align: baseline; }
.r3-list tr.is-sel td:first-child { box-shadow: inset 3px 0 0 var(--accent); padding-left: 6px; }
.r3-obs-h { margin-top: var(--s-4); }
.r3-obs { list-style: none; margin: 0; padding: 0; font-size: var(--fs-14); }
.r3-obs li { display: grid; grid-template-columns: 48px 16px minmax(0, 1fr); gap: var(--s-2); align-items: center; padding: 5px 0; border-bottom: 1px solid var(--line); }
.r3-obs__t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--ink-2); }

/* ---- Sheet view */
.sv-bar { display: flex; align-items: baseline; justify-content: space-between; gap: var(--s-3); flex-wrap: wrap; }
.sv-meta { margin-bottom: var(--s-2); }
.sv-page { background: #DDE2E7; padding: var(--s-2); }
.sv-img { position: relative; }
.sv-img img { display: block; width: 100%; height: auto; background: var(--surface); }
.sv-line { position: absolute; top: 0; bottom: 0; border-left: 2px solid var(--accent); pointer-events: none; }
.sv-line span { position: absolute; top: 6px; left: 4px; background: var(--accent); color: var(--on-accent); font-size: var(--fs-12); font-weight: 600; padding: 1px 6px; white-space: nowrap; }
.sv-nav { display: flex; justify-content: space-between; align-items: center; padding-top: var(--s-2); font-size: var(--fs-14); }

/* ---- Register */
.reg { display: flex; flex-direction: column; gap: var(--s-3); }
.reg-bar { display: flex; align-items: center; gap: var(--s-3); flex-wrap: wrap; }
.reg-bar select { height: 30px; font-size: var(--fs-13); }
.reg-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: var(--fs-14); }
.reg-table th { position: sticky; top: 0; background: var(--surface-2); color: var(--ink-2); font-size: var(--fs-13); font-weight: var(--w-strong); text-align: left; padding: 0 var(--s-2); height: 32px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.reg-table td { padding: 0 var(--s-2); height: 32px; border-bottom: 1px solid var(--line); white-space: nowrap; vertical-align: middle; }
.reg-table tbody tr.reg-row { cursor: pointer; }
.reg-table tbody tr.reg-row:hover { background: var(--surface-2); }
.reg-table tbody tr.is-open { background: var(--accent-tint); }
.reg-table tbody tr.is-open td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
.reg-table .reg-tw { width: 18px; color: var(--muted); }
.reg-table .reg-tw button { all: unset; cursor: pointer; padding: 0 4px; }
.reg-table .reg-tw button:focus-visible { box-shadow: var(--focus); }
.reg-cell--same { color: var(--muted); font-size: var(--fs-13); }
.reg-cell--same .source-ref, .reg-cell--diff .source-ref { font-size: var(--fs-13); }
.reg-cell--quiet { color: var(--muted); }
.reg-exp td { white-space: normal; height: auto; padding: var(--s-2) var(--s-4) var(--s-4) 0; background: var(--surface-2); }
.reg-exp__box { display: flex; gap: var(--s-6); align-items: flex-start; background: var(--surface); border: 1px solid var(--line); padding: var(--s-3) var(--s-4); }
.reg-exp__src { flex: 1; border-collapse: collapse; font-size: var(--fs-14); }
.reg-exp__src td { padding: 6px var(--s-3) 6px 0; border-bottom: 1px solid var(--line); height: auto; white-space: normal; vertical-align: baseline; }
.reg-exp__q { color: var(--ink-2); }
.reg-exp__side { min-width: 220px; font-size: var(--fs-14); display: flex; flex-direction: column; gap: var(--s-1); }
.reg-foot { display: flex; justify-content: space-between; align-items: center; gap: var(--s-3); font-size: var(--fs-13); color: var(--muted); flex-wrap: wrap; }
.reg-pager { display: flex; gap: var(--s-2); align-items: center; }
.reg-wrap { background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); overflow: auto; }
.reg-counts td.reg-n { font-variant-numeric: tabular-nums; }
.reg-chips { display: flex; flex-wrap: wrap; gap: var(--s-1) var(--s-3); white-space: normal; padding: 6px 0; }
.reg-chips > span { display: inline-flex; gap: 6px; align-items: baseline; }

@media (max-width: 1100px) {
  .cor-below, .r3-cards { grid-template-columns: 1fr; }
  .cor-side { position: static; }
}
`;if(typeof document<"u"&&!document.getElementById("cor-styles")){let r=document.createElement("style");r.id="cor-styles",r.textContent=m,document.head.appendChild(r)}export{h as a,b,w as c,k as d,y as e};
