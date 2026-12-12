function s(r){let a=String(r??"").trim(),o=a.match(/^(?:ch\.?\s*)?(\d{1,3})\s*\+\s*(\d{1,3})$/i);if(o)return Number(o[1])*1e3+Number(o[2]);let e=a.match(/^(?:ch\.?\s*)?(\d{1,3}(?:\.\d+)?)\s*(?:km)?$/i);return e?Math.round(Number(e[1])*1e3):null}var l=r=>`${Math.floor(r/1e3)}+${String(Math.round(r%1e3)).padStart(3,"0")}`;function p(r,a){if(!r?.length||a<r[0][2]||a>r[r.length-1][2])return null;let o=r.findIndex(i=>i[2]>=a);o<1&&(o=Math.min(1,r.length-1));let e=r[Math.max(0,o-1)],t=r[o],n=t[2]===e[2]?0:(a-e[2])/(t[2]-e[2]);return{lat:e[0]+(t[0]-e[0])*n,lon:e[1]+(t[1]-e[1])*n,i:o}}function d(r,a,o=96){let e=156543.03*Math.cos(a*Math.PI/180)/2**r,t=[100,200,500,1e3,2e3,5e3,1e4,2e4,5e4,1e5];return t.find(n=>n/e>=o)||t[t.length-1]}var c="viz-geo",x=`
.geo-bar { display: flex; flex-wrap: wrap; gap: var(--s-3); align-items: center; margin-bottom: var(--s-3); }
.geo-bar .seg button { min-height: 40px; }
.geo-goto { display: flex; gap: var(--s-2); align-items: center; }
.geo-goto input { min-height: 40px; width: 150px; padding: 0 var(--s-3); border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; font-variant-numeric: tabular-nums; }
.geo-msg { font-size: 12.5px; color: var(--sev-major-text); min-height: 18px; }
.geo-stage { position: relative; height: 540px; border: 1px solid var(--border-strong); border-radius: var(--r-lg); overflow: hidden;
  background: var(--surface-2) repeating-linear-gradient(0deg, transparent 0 39px, var(--border) 39px 40px), repeating-linear-gradient(90deg, transparent 0 39px, var(--border) 39px 40px); }
.geo-stage.tall { height: 600px; }
@media (max-width: 640px) { .geo-stage, .geo-stage.tall { height: 440px; } .geo-goto input { width: 120px; } }
.geo-map, .geo-canvas { position: absolute; inset: 0; background: transparent; }
.geo-canvas canvas { display: block; width: 100%; height: 100%; outline: none; }
.geo-canvas:focus-visible, .geo-map:focus-visible, .leaflet-container:focus-visible { outline: 3px solid var(--focus); outline-offset: -3px; }
.geo-ctl { position: absolute; top: var(--s-3); right: var(--s-3); z-index: 500; display: grid; gap: 6px; }
.geo-ctl .viz-btn { box-shadow: var(--sh-2); width: 44px; min-height: 44px; padding: 0; font-size: 20px; line-height: 1; }
.geo-legend { position: absolute; left: var(--s-3); bottom: var(--s-3); z-index: 500; background: color-mix(in srgb, var(--surface) 92%, transparent); border: 1px solid var(--border-strong);
  border-radius: var(--r-md); padding: var(--s-2) var(--s-3); font-size: 12px; box-shadow: var(--sh-2); max-width: 70%; }
.geo-legend ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 4px 12px; }
.geo-legend li { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
.geo-legend .sw-line { width: 18px; height: 4px; border-radius: 2px; background: var(--signal); border: 1px solid var(--surface); }
.geo-hint { position: absolute; left: var(--s-3); top: var(--s-3); z-index: 500; font-size: 12px; color: var(--text-2); background: color-mix(in srgb, var(--surface) 90%, transparent);
  border: 1px solid var(--border); border-radius: var(--r-md); padding: 4px var(--s-3); max-width: 60%; box-shadow: var(--sh-1); }
.geo-note { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); z-index: 400; background: var(--surface); border: 1px solid var(--border-strong);
  border-radius: var(--r-md); padding: var(--s-3) var(--s-4); font-size: 13px; max-width: min(88%, 380px); text-align: center; box-shadow: var(--sh-2); pointer-events: none; }
.geo-skel { position: absolute; inset: 0; z-index: 600; display: grid; place-items: center; background: var(--surface-2); }
.geo-list { margin-top: var(--s-3); }
.geo-list ul { list-style: none; margin: var(--s-2) 0 0; padding: 0; display: grid; gap: 6px; max-height: 260px; overflow: auto; }
.geo-list li { display: flex; gap: 6px; }
.geo-list li > button:first-child { display: flex; width: 100%; align-items: center; gap: var(--s-3); text-align: left; min-height: 40px; padding: 4px var(--s-3);
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--r-md); color: var(--text); font: inherit; font-size: 13px; cursor: pointer; }
.geo-list button:hover { background: var(--surface-2); border-color: var(--border-strong); }
.geo-list .ch { font-weight: 700; min-width: 70px; }
.geo-list .ttl { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
/* leaflet skin */
.leaflet-container { background: transparent; font-family: var(--font-ui); }
.leaflet-container a { color: var(--accent-text); }
.leaflet-control-attribution { font-size: 10.5px; background: color-mix(in srgb, var(--surface) 85%, transparent) !important; color: var(--text-2); }
.leaflet-control-attribution a { color: var(--accent-text); }
.leaflet-container .aln-casing { stroke: var(--surface); stroke-opacity: .95; fill: none; }
.leaflet-container .aln-line { stroke: var(--signal); fill: none; }
.leaflet-container .aln-design { stroke: var(--surface); stroke-opacity: .8; fill: none; }
.tick-icon { pointer-events: none; }
.tick-dot { position: absolute; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; background: var(--ink); border: 2px solid var(--surface); }
.tick-label { position: absolute; transform: translate(8px, -22px); white-space: nowrap; background: var(--primary); color: var(--on-primary); font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: var(--r-pill); box-shadow: var(--sh-1); }
.pin-icon { background: none; border: 0; filter: drop-shadow(0 1px 2px rgba(0,0,0,.55)); transition: transform var(--d-fast) var(--ease); }
.pin-icon:hover, .pin-icon:focus-visible { transform: scale(1.18); }
.pin-icon:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; border-radius: 50%; }
.pin-icon.is-hot svg { animation: pinpulse 1.2s var(--ease) 2; }
@keyframes pinpulse { 50% { transform: scale(1.45); } }
@media (prefers-reduced-motion: reduce) { .pin-icon.is-hot svg { animation: none; } .pin-icon { transition: none; } }
.pin-icon.cluster { position: relative; }
.cluster-n { position: absolute; inset: 0; display: grid; place-items: center; color: #fff; font-size: 13px; text-shadow: 0 1px 2px rgba(0,0,0,.6); pointer-events: none; padding-top: 2px; }
.cl-minor .cluster-n { color: var(--ink); text-shadow: none; }
.pin-tip { background: var(--surface); color: var(--text); border: 1px solid var(--border-strong); border-radius: var(--r-md); box-shadow: var(--sh-2); font-size: 12.5px; white-space: normal; max-width: 260px; }
.pin-tip::before { border-top-color: var(--border-strong) !important; }
.tip-hint { color: var(--muted); font-size: 11.5px; }
.flag-icon { background: none; border: 0; }
.flag-icon .flag { transform: translate(-50%, -100%); display: inline-flex; flex-direction: column; align-items: center; font-weight: 700; font-size: 12px; }
.flag-icon .flag span { background: var(--signal); color: var(--on-signal); padding: 2px 8px; border-radius: var(--r-pill); border: 2px solid var(--surface); white-space: nowrap; }
.flag-icon .flag i { width: 2px; height: 16px; background: var(--on-signal); }
`;export{s as a,l as b,p as c,d,c as e,x as f};
