import{b as p,c as m}from"./chunk-GEE3RAF6.js";import{h as s,j as c}from"./chunk-TCABJV65.js";import{a as h}from"./chunk-65BOO44Z.js";import{a as v}from"./chunk-B3WFQ5IL.js";import{c as l}from"./chunk-VL2CKMNB.js";var u=l(h()),f=new Set;function z(r,e){if(f.has(r)||typeof document>"u")return;f.add(r);let i=document.createElement("style");i.setAttribute("data-feature",r),i.textContent=e,document.head.appendChild(i)}function x(r,e){(0,u.useInsertionEffect)(()=>z(r,e),[r,e])}var b="viz-shared",g=`
.viz-head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s-2) var(--s-3); margin-bottom: var(--s-3); }
.viz-head h3 { margin: 0; display: flex; align-items: center; gap: var(--s-2); }
.viz-head .viz-sub { color: var(--muted); font-size: 13px; }
.viz-head .spacer { flex: 1; }
.viz-note { color: var(--muted); font-size: 12.5px; line-height: 1.5; margin-top: var(--s-2); }
.viz-note b { color: var(--text-2); }
.viz-stats { display: flex; flex-wrap: wrap; gap: var(--s-3); margin: var(--s-3) 0; }
.viz-stat { flex: 1 1 120px; min-width: 110px; padding: var(--s-3) var(--s-4); border: 1px solid var(--border); border-radius: var(--r-md); background: var(--surface-2); }
.viz-stat b { display: block; font-size: 26px; line-height: 1.1; font-variant-numeric: tabular-nums; font-family: var(--font-display); }
.viz-stat span { font-size: 12.5px; color: var(--text-2); }
.viz-stat small { display: block; font-size: 11.5px; color: var(--muted); margin-top: 2px; }
.viz-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 40px; min-width: 40px; padding: 0 var(--s-3);
  border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; font-weight: 600;
  font-size: 13px; cursor: pointer; transition: background var(--d-fast) var(--ease), transform var(--d-fast) var(--ease); }
.viz-btn:hover { background: var(--surface-2); }
.viz-btn:active { transform: scale(.96); }
.viz-btn[aria-pressed="true"] { background: var(--primary); color: var(--on-primary); border-color: var(--primary); }
.viz-btn[disabled] { opacity: .5; cursor: not-allowed; }
.viz-btn.ghost { border-color: transparent; background: transparent; }
.viz-chip { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 var(--s-3); border-radius: var(--r-pill); border: 1px solid var(--border-strong);
  background: var(--surface); color: var(--text-2); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.viz-chip[aria-pressed="true"] { background: var(--primary); color: var(--on-primary); border-color: var(--primary); }
.viz-chip b { font-variant-numeric: tabular-nums; opacity: .85; }
.viz-chip svg { flex: none; }
.viz-filters { display: flex; flex-wrap: wrap; gap: var(--s-2); align-items: center; margin-bottom: var(--s-3); }
.viz-filters .viz-label { font-size: 12.5px; color: var(--muted); font-weight: 600; margin-right: 2px; }
.viz-table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: var(--r-md); }
.viz-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.viz-table th { text-align: left; padding: var(--s-2) var(--s-3); background: var(--surface-2); color: var(--text-2); font-size: 12px; position: sticky; top: 0; white-space: nowrap; }
.viz-table td { padding: var(--s-2) var(--s-3); border-top: 1px solid var(--border); vertical-align: top; }
.viz-table td.num, .viz-table th.num { text-align: right; font-variant-numeric: tabular-nums; }
.viz-details { margin-top: var(--s-3); }
.viz-details > summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--accent-text); min-height: 32px; display: inline-flex; align-items: center; }
.viz-skel { display: grid; gap: var(--s-3); }
.viz-sevtag { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; font-size: 12.5px; }
.viz-sevtag svg { flex: none; }
@media (max-width: 480px) { .viz-stat { flex-basis: 45%; } .viz-stat b { font-size: 22px; } }
`;var t=l(v());function N(){x(b,g)}function I({sev:r,size:e=16,label:i=!1}){let o=p[r]||p.Advisory;return(0,t.jsxs)("span",{className:"viz-sevtag",style:{color:`var(${o.text})`},children:[(0,t.jsx)("svg",{width:e,height:e,viewBox:"0 0 24 24","aria-hidden":"true",focusable:"false",children:(0,t.jsx)("path",{d:o.path,fill:m(r),stroke:"var(--surface)",strokeWidth:"1.5",strokeLinejoin:"round"})}),i?r:(0,t.jsx)("span",{className:"sr-only",children:r})]})}function _({height:r=260,label:e="Loading"}){return(0,t.jsxs)("div",{className:"viz-skel",role:"status","aria-label":e,children:[(0,t.jsx)(s,{h:22,w:"40%"}),(0,t.jsx)(s,{h:r}),(0,t.jsx)(s,{h:14,w:"70%"})]})}function E({children:r,tone:e="warn"}){return(0,t.jsx)(c,{tone:e,children:r})}function L({summary:r="Show as table",columns:e,rows:i}){return(0,t.jsxs)("details",{className:"viz-details",children:[(0,t.jsx)("summary",{children:r}),(0,t.jsx)("div",{className:"viz-table-wrap",style:{marginTop:8},children:(0,t.jsxs)("table",{className:"viz-table",children:[(0,t.jsx)("thead",{children:(0,t.jsx)("tr",{children:e.map((o,a)=>(0,t.jsx)("th",{className:a?"num":"",scope:"col",children:o},o))})}),(0,t.jsx)("tbody",{children:i.map((o,a)=>(0,t.jsx)("tr",{children:o.map((n,d)=>(0,t.jsx)("td",{className:d?"num":"",children:n},d))},a))})]})})]})}function j(r,e){let i=n=>`"${String(n??"").replace(/"/g,'""')}"`,o="\uFEFF"+e.map(n=>n.map(i).join(",")).join(`
`),a=document.createElement("a");a.href=URL.createObjectURL(new Blob([o],{type:"text/csv;charset=utf-8"})),a.download=r,document.body.appendChild(a),a.click(),a.remove(),setTimeout(()=>URL.revokeObjectURL(a.href),4e3)}export{z as a,N as b,I as c,_ as d,E as e,L as f,j as g};
