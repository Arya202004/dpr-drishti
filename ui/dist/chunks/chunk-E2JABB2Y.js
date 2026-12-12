import{b as p,c as m}from"./chunk-GEE3RAF6.js";import{j as s,l as c}from"./chunk-OZ7O7X7Z.js";import{a as h}from"./chunk-BNRQACNG.js";import{a as v}from"./chunk-B3WFQ5IL.js";import{c as l}from"./chunk-VL2CKMNB.js";var u=l(h()),f=new Set;function z(t,e){if(f.has(t)||typeof document>"u")return;f.add(t);let i=document.createElement("style");i.setAttribute("data-feature",t),i.textContent=e,document.head.appendChild(i)}function b(t,e){(0,u.useInsertionEffect)(()=>z(t,e),[t,e])}var x="viz-shared",g=`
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
`;var a=l(v());function I(){b(x,g)}function N({sev:t,size:e=16,label:i=!1}){let o=p[t]||p.Advisory;return(0,a.jsxs)("span",{className:"viz-sevtag",style:{color:`var(${o.text})`},children:[(0,a.jsx)("svg",{width:e,height:e,viewBox:"0 0 24 24","aria-hidden":"true",focusable:"false",children:(0,a.jsx)("path",{d:o.path,fill:m(t),stroke:"var(--surface)",strokeWidth:"1.5",strokeLinejoin:"round"})}),i?t:(0,a.jsx)("span",{className:"sr-only",children:t})]})}function _({height:t=260,label:e="Loading"}){return(0,a.jsxs)("div",{className:"viz-skel",role:"status","aria-label":e,children:[(0,a.jsx)(s,{h:22,w:"40%"}),(0,a.jsx)(s,{h:t}),(0,a.jsx)(s,{h:14,w:"70%"})]})}function E({children:t,tone:e="warn"}){return(0,a.jsx)(c,{tone:e,children:t})}function L({summary:t="Show as table",columns:e,rows:i}){return(0,a.jsxs)("details",{className:"viz-details",children:[(0,a.jsx)("summary",{children:t}),(0,a.jsx)("div",{className:"viz-table-wrap",tabIndex:0,role:"region","aria-label":"Chart data table",style:{marginTop:8},children:(0,a.jsxs)("table",{className:"viz-table",children:[(0,a.jsx)("thead",{children:(0,a.jsx)("tr",{children:e.map((o,r)=>(0,a.jsx)("th",{className:r?"num":"",scope:"col",children:o},o))})}),(0,a.jsx)("tbody",{children:i.map((o,r)=>(0,a.jsx)("tr",{children:o.map((n,d)=>(0,a.jsx)("td",{className:d?"num":"",children:n},d))},r))})]})})]})}function j(t,e){let i=n=>`"${String(n??"").replace(/"/g,'""')}"`,o="\uFEFF"+e.map(n=>n.map(i).join(",")).join(`
`),r=document.createElement("a");r.href=URL.createObjectURL(new Blob([o],{type:"text/csv;charset=utf-8"})),r.download=t,document.body.appendChild(r),r.click(),r.remove(),setTimeout(()=>URL.revokeObjectURL(r.href),4e3)}export{z as a,I as b,N as c,_ as d,E as e,L as f,j as g};
