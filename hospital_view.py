"""
Hospital floor-plan view of the simulation (HTML + canvas, no extra libraries).

Layout (virtual hospital, Hospital Clinic scale):
  - Emergency Department (left): triage, treatment boxes and the boarding area,
    where admitted ED patients wait for a ward bed.
  - Inpatient block (right): 24 wards x 32 beds (16 double rooms each) = 768 beds.
    Wards next to the ED take emergency admissions; the rest are surgical (planned).
  - Each day, discharged patients leave and new patients walk to their bed
    (from the ED or from the Admissions office for planned surgery).

build_html(runs, arrivals) returns a standalone HTML page; app.py embeds it
in Streamlit, and it can also be saved and opened in any browser.
"""
import json
import numpy as np

BEDS_PER_WARD = 32


def _encode(runs, arrivals):
    data = {"dates": [d.strftime("%a %d %b %Y") for d in arrivals["date"]],
            "short": [d.strftime("%d %b") for d in arrivals["date"]],
            "visits": arrivals["ed_visits"].astype(int).tolist(),
            "strategies": {}}
    for name, (daily, snaps) in runs.items():
        occ = snaps["occ"]
        base = snaps["base_pool"]
        data["base"] = "".join(map(str, base.tolist()))
        lent = [np.flatnonzero((p == 0) & (base == 1)).tolist() for p in snaps["pool"]]
        data["strategies"][name] = {
            "occ": ["".join(map(str, row.tolist())) for row in occ],
            "new": [n.tolist() for n in snaps["new"]],
            "lent": lent,
            "waiting": daily["waiting"].astype(int).tolist(),
            "cancelled": daily["cancelled"].astype(int).tolist(),
            "edBeds": daily["ed_beds"].astype(int).tolist(),
            "edOcc": daily["ed_occupancy"].round(3).tolist(),
            "surgOcc": daily["surg_occupancy"].round(3).tolist(),
        }
    return data


def build_html(runs, arrivals, threshold=0.85, title="Virtual hospital"):
    data = _encode(runs, arrivals)
    return (TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":")))
                    .replace("__T__", f"{threshold:.0%}")
                    .replace("__TITLE__", title))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · bed-sharing simulation</title>
<style>
:root{--ink:#1f2937;--muted:#6b7280;--line:#d6dbe3;--bg:#f4f6f9;--ed:#d9480f;--plan:#1c64b0;
      --wait:#b42318;--lent:#e0b100;--card:#fff}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
.wrap{max-width:1640px;margin:0 auto;padding:14px 18px}
header{display:flex;align-items:center;gap:18px;flex-wrap:wrap}
h1{font-size:18px;margin:0;font-weight:650;letter-spacing:-.01em}
.sub{color:var(--muted);font-size:12.5px}
.date{font-size:20px;font-weight:650;margin-left:auto;font-variant-numeric:tabular-nums}
.bar{display:flex;gap:10px;align-items:center;margin:12px 0 10px;flex-wrap:wrap}
.seg{display:inline-flex;background:#e6eaf0;border-radius:9px;padding:3px}
.seg button{border:0;background:transparent;padding:6px 12px;border-radius:7px;font:inherit;font-size:13px;cursor:pointer;color:#374151}
.seg button.on{background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.12);font-weight:600;color:#111}
.btn{border:1px solid var(--line);background:#fff;border-radius:8px;padding:6px 12px;font:inherit;font-size:13px;cursor:pointer}
.btn:hover{background:#f9fafb}
input[type=range]{flex:1;min-width:220px;accent-color:#334155}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;margin-bottom:10px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:9px 12px}
.kpi .l{font-size:11.5px;color:var(--muted)}
.kpi .v{font-size:21px;font-weight:650;font-variant-numeric:tabular-nums;margin-top:2px}
.kpi .v small{font-size:12px;font-weight:500;color:var(--muted)}
.main{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:12px;align-items:start}
@media (max-width:1300px){.main{grid-template-columns:1fr}.side{display:grid;grid-template-columns:repeat(3,1fr)}.kpis{grid-template-columns:repeat(3,1fr)}}
.plan{background:#fff;border:1px solid var(--line);border-radius:12px;padding:6px}
canvas{display:block;width:100%;height:auto}
.side{display:flex;flex-direction:column;gap:12px}
.panel{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px}
.panel h3{margin:0 0 8px;font-size:13px;font-weight:650}
.legend div{display:flex;align-items:center;gap:8px;font-size:12.5px;margin:5px 0}
.sw{width:16px;height:11px;border-radius:3px;border:1px solid rgba(0,0,0,.15)}
.dot{width:10px;height:10px;border-radius:50%}
table{width:100%;border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}
th,td{padding:5px 4px;text-align:right;border-bottom:1px solid #eef0f3}
th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:500}
tr.cur td{font-weight:650}
.note{font-size:11.5px;color:var(--muted);line-height:1.45}
</style></head><body><div class="wrap">
<header>
  <div><h1>__TITLE__ — sharing beds between emergency and planned admissions</h1>
  <div class="sub">768 beds · ~465 ED visits/day · threshold T = __T__ · year 2023 · provisional parameters</div></div>
  <div class="date" id="date"></div>
</header>
<div class="bar">
  <div class="seg" id="strat"></div>
  <button class="btn" id="play">▶ Play</button>
  <div class="seg" id="speed"><button data-s="1">1×</button><button data-s="2" class="on">2×</button><button data-s="4">4×</button><button data-s="8">8×</button></div>
  <input type="range" id="day" min="0" value="0">
</div>
<div class="kpis">
  <div class="kpi"><div class="l">ED visits today</div><div class="v" id="k1"></div></div>
  <div class="kpi"><div class="l">Beds for emergency admissions</div><div class="v" id="k2"></div></div>
  <div class="kpi"><div class="l">Occupancy emergency wards</div><div class="v" id="k3"></div></div>
  <div class="kpi"><div class="l">Occupancy surgical wards</div><div class="v" id="k4"></div></div>
  <div class="kpi"><div class="l">Patients waiting for a bed</div><div class="v" id="k5" style="color:var(--wait)"></div></div>
  <div class="kpi"><div class="l">Planned surgery cancelled today</div><div class="v" id="k6"></div></div>
</div>
<div class="main">
  <div class="plan"><canvas id="cv"></canvas></div>
  <div class="side">
    <div class="panel legend"><h3>Legend</h3>
      <div><span class="sw" style="background:#fde3d3"></span>Bed in an emergency-admission ward</div>
      <div><span class="sw" style="background:#dce8f7"></span>Bed in a surgical ward</div>
      <div><span class="sw" style="background:#f9df7a;border-color:#c79a00"></span>Surgical bed lent to emergencies</div>
      <div><span class="dot" style="background:var(--ed)"></span>Patient admitted from the ED</div>
      <div><span class="dot" style="background:var(--plan)"></span>Planned (surgical) patient</div>
      <div><span class="dot" style="background:var(--wait)"></span>Admitted, waiting for a bed (boarding)</div>
    </div>
    <div class="panel"><h3>Year so far — all strategies</h3>
      <table id="cum"><thead><tr><th></th><th>Waiting<br>patient-days</th><th>Cancelled<br>surgery</th></tr></thead><tbody></tbody></table>
      <canvas id="spark" style="margin-top:10px"></canvas>
      <div class="note" style="margin-top:6px">Patients waiting for a bed per day (S0 grey, selected strategy coloured).</div>
    </div>
    <div class="panel note"><b>S0</b> fixed split of beds. <b>S1</b> lends free surgical beds when emergency occupancy reaches T and gives them back when it drops. <b>S2</b> does the same one day earlier, using the forecast.</div>
  </div>
</div></div>
<script>
const D = __DATA__;
const N = D.base.length, NW = Math.ceil(N/32), DAYS = D.dates.length;
const NAMES = Object.keys(D.strategies);
let strat = NAMES.includes("S1") ? "S1" : NAMES[0], day = 0, playing = false, speed = 2;

// ---------------- geometry (logical canvas 1500 x 868) ----------------
const W = 1500, H = 868;
const cv = document.getElementById("cv"), ctx = cv.getContext("2d");
const ED = {x:12, y:12, w:300, h:844};
const COLS = 4, ROWS = 6, GX = 336, GY = 12, WW = 278, WH = 124, GAPX = 12, GAPY = 9;
const ROOM_W = (WW-16)/8;
const beds = [];               // {x,y,ward}
const wardBox = [];
for (let w = 0; w < NW; w++) {
  const c = Math.floor(w/ROWS), r = w % ROWS;      // column-major: first wards next to the ED
  const x = GX + c*(WW+GAPX), y = GY + r*(WH+GAPY);
  wardBox.push({x, y});
  for (let k = 0; k < 32; k++) {
    const room = Math.floor(k/2), side = room < 8 ? 0 : 1, ri = room % 8, b = k % 2;
    const rx = x + 8 + ri*ROOM_W;
    const ry = side === 0 ? y + 22 : y + 80;
    beds.push({x: rx + 9 + b*15, y: ry + 6, ward: w, side});
  }
}
const CORR_Y = w => wardBox[w].y + 66;            // ward corridor centre
const SPINE_X = 322;                               // main corridor between ED and wards
const BOARD = {x: ED.x+16, y: 470, w: ED.w-32, h: 232};
const ADM = {x: GX + 2*(WW+GAPX) - 90, y: H-2};    // admissions office (bottom)

function seatXY(i){ const cols = 12, c = i % cols, r = Math.floor(i/cols);
  return {x: BOARD.x + 16 + c*22, y: BOARD.y + 40 + r*22}; }

// ---------------- static floor plan (drawn once) ----------------
const bg = document.createElement("canvas");
function rr(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath();}
function drawStatic(scale){
  bg.width = W*scale; bg.height = H*scale;
  const g = bg.getContext("2d"); g.setTransform(scale,0,0,scale,0,0);
  g.fillStyle="#fff"; g.fillRect(0,0,W,H);
  // main corridor
  g.fillStyle="#eef1f5"; g.fillRect(SPINE_X-9, 12, 18, H-24);
  g.fillRect(SPINE_X-9, H-30, ADM.x-SPINE_X+60, 18);
  // ED building
  g.fillStyle="#fbfbfc"; g.strokeStyle="#9aa4b2"; g.lineWidth=1.6; rr(g,ED.x,ED.y,ED.w,ED.h,8); g.fill(); g.stroke();
  g.fillStyle="#b42318"; rr(g,ED.x,ED.y,ED.w,30,8); g.fill(); g.fillRect(ED.x,ED.y+20,ED.w,10);
  g.fillStyle="#fff"; g.font="600 13px Inter,system-ui,sans-serif"; g.fillText("EMERGENCY DEPARTMENT", ED.x+14, ED.y+20);
  // triage + boxes
  g.font="600 11px Inter,system-ui,sans-serif"; g.fillStyle="#374151";
  g.strokeStyle="#c3cad5"; g.lineWidth=1;
  rr(g,ED.x+16,ED.y+46,120,56,5); g.stroke(); g.fillText("Triage", ED.x+26, ED.y+64);
  rr(g,ED.x+148,ED.y+46,136,56,5); g.stroke(); g.fillText("Reception", ED.x+158, ED.y+64);
  g.fillText("Treatment boxes", ED.x+16, ED.y+126);
  for (let i=0;i<16;i++){ const bx = ED.x+16+(i%4)*68, by = ED.y+134+Math.floor(i/4)*52;
    g.strokeStyle="#c3cad5"; rr(g,bx,by,60,44,4); g.stroke();
    g.fillStyle="#eef1f5"; rr(g,bx+20,by+8,20,28,4); g.fill(); g.fillStyle="#374151"; }
  // boarding area
  g.fillStyle="#fff5f4"; g.strokeStyle="#e4a59d"; g.lineWidth=1.4; rr(g,BOARD.x,BOARD.y,BOARD.w,BOARD.h,7); g.fill(); g.stroke();
  g.fillStyle="#b42318"; g.font="600 11.5px Inter,system-ui,sans-serif";
  g.fillText("Boarding area", BOARD.x+12, BOARD.y+18);
  g.font="11px Inter,system-ui,sans-serif"; g.fillStyle="#8a3b33";
  g.fillText("admitted, waiting for a ward bed", BOARD.x+12, BOARD.y+31);
  for (let i=0;i<96;i++){const s=seatXY(i); g.fillStyle="#f3d9d5"; rr(g,s.x-6,s.y-6,12,12,3); g.fill();}
  // entrance
  g.fillStyle="#374151"; g.font="600 11px Inter,system-ui,sans-serif";
  g.fillText("▲ Ambulance & walk-in entrance", ED.x+16, ED.y+ED.h-20);
  // admissions office
  g.fillStyle="#eef4fb"; g.strokeStyle="#9db8da"; rr(g,ADM.x-80,H-44,160,34,6); g.fill(); g.stroke();
  g.fillStyle="#1c64b0"; g.font="600 11px Inter,system-ui,sans-serif"; g.fillText("Admissions (planned)", ADM.x-66, H-23);
  // wards
  for (let w=0; w<NW; w++){
    const {x,y} = wardBox[w];
    const isED = D.base[w*32+31] === "0";
    g.fillStyle="#fbfcfd"; g.strokeStyle="#9aa4b2"; g.lineWidth=1.3; rr(g,x,y,WW,WH,6); g.fill(); g.stroke();
    g.fillStyle = isED ? "#fbe6da" : "#e3edf9"; rr(g,x+1,y+1,WW-2,17,5); g.fill();
    g.fillStyle = isED ? "#9a3412" : "#1e4f8a"; g.font="600 10.5px Inter,system-ui,sans-serif";
    const fl = Math.floor(w%ROWS)+1, wing = "ABCD"[Math.floor(w/ROWS)];
    g.fillText(`Ward ${fl}${wing} · ${isED ? "Medical (from ED)" : "Surgical"}`, x+8, y+13);
    // corridor
    g.fillStyle="#eef1f5"; g.fillRect(x+4, y+60, WW-8, 12);
    g.fillStyle="#cfd6e0"; rr(g,x+WW/2-22,y+61,44,10,2); g.fill();
    // rooms
    g.strokeStyle="#c3cad5"; g.lineWidth=1;
    for (let s=0;s<2;s++) for (let i=0;i<8;i++){
      const rx = x+8+i*ROOM_W, ry = s===0 ? y+20 : y+74;
      g.strokeRect(rx, ry, ROOM_W, 40);
      g.strokeStyle="#fbfcfd"; g.lineWidth=2;               // door gap on corridor side
      g.beginPath(); const dy = s===0 ? ry+40 : ry; g.moveTo(rx+ROOM_W-12,dy); g.lineTo(rx+ROOM_W-4,dy); g.stroke();
      g.strokeStyle="#c3cad5"; g.lineWidth=1;
    }
  }
  g.fillStyle="#6b7280"; g.font="10.5px Inter,system-ui,sans-serif";
  g.save(); g.translate(SPINE_X+4, 420); g.rotate(-Math.PI/2); g.fillText("MAIN CORRIDOR", -40, 0); g.restore();
}

// ---------------- dynamic layer ----------------
const COL = {bedED:"#fde3d3", bedS:"#dce8f7", bedL:"#f9df7a", lentStroke:"#c79a00",
             ed:"#d9480f", plan:"#1c64b0", wait:"#b42318"};
function bedRect(c,b,fill,stroke){ c.fillStyle=fill; rr(c,b.x-5,b.y,11,26,3); c.fill();
  if(stroke){c.strokeStyle=stroke;c.lineWidth=1.2;c.stroke();}
  c.fillStyle="rgba(255,255,255,.9)"; rr(c,b.x-3.5,b.y+2,8,5,1.5); c.fill(); }
function patient(c,x,y,col,a){ c.globalAlpha=a; c.fillStyle=col; c.beginPath(); c.arc(x,y,4.3,0,7); c.fill(); c.globalAlpha=1; }

function pathPoint(b, src, t){
  // src -> main corridor -> ward corridor -> bed
  const wy = CORR_Y(b.ward);
  const pts = src === "ed" ? [{x:BOARD.x+BOARD.w-10,y:BOARD.y+20},{x:SPINE_X,y:BOARD.y+20},{x:SPINE_X,y:wy},{x:b.x,y:wy},{x:b.x,y:b.y+13}]
                           : [{x:ADM.x,y:H-30},{x:SPINE_X+20,y:H-21},{x:SPINE_X,y:wy},{x:b.x,y:wy},{x:b.x,y:b.y+13}];
  let L=[0]; for(let i=1;i<pts.length;i++) L.push(L[i-1]+Math.hypot(pts[i].x-pts[i-1].x, pts[i].y-pts[i-1].y));
  const target = t*L[L.length-1];
  for(let i=1;i<pts.length;i++) if (target<=L[i]) { const f=(target-L[i-1])/(L[i]-L[i-1]||1);
    return {x:pts[i-1].x+f*(pts[i].x-pts[i-1].x), y:pts[i-1].y+f*(pts[i].y-pts[i-1].y)}; }
  return pts[pts.length-1];
}

let scale = 1;
function resize(){
  const w = cv.parentElement.clientWidth - 12; scale = (w/W)*(window.devicePixelRatio||1);
  cv.width = W*scale; cv.height = H*scale; drawStatic(scale); render(1);
}

function render(t){   // t in [0,1]: progress of the transition from day-1 to day
  const S = D.strategies[strat];
  const cur = S.occ[day], prev = day>0 ? S.occ[day-1] : cur;
  const lentNow = new Set(S.lent[day]), lentPrev = new Set(day>0 ? S.lent[day-1] : S.lent[day]);
  const isNew = new Set(day>0 ? S.new[day] : []);
  ctx.setTransform(1,0,0,1,0,0); ctx.drawImage(bg,0,0); ctx.setTransform(scale,0,0,scale,0,0);
  const phaseA = Math.min(1, t/0.3), phaseB = Math.max(0, Math.min(1, (t-0.3)/0.65));
  const ease = x => x<.5 ? 2*x*x : 1-Math.pow(-2*x+2,2)/2;
  const walkers = [];
  for (let i=0;i<N;i++){
    const b = beds[i], base = D.base[i];
    const lent = (phaseA>=1 ? lentNow : lentPrev).has(i);
    bedRect(ctx, b, lent ? COL.bedL : (base==="0" ? COL.bedED : COL.bedS), lent ? COL.lentStroke : null);
    const p = prev[i], c = cur[i];
    const leaving = p !== "0" && (c === "0" || isNew.has(i));
    if (leaving && phaseA < 1) patient(ctx, b.x, b.y+13, p==="1"?COL.ed:COL.plan, 1-phaseA);
    if (isNew.has(i)) { if (phaseB >= 1) patient(ctx, b.x, b.y+13, c==="1"?COL.ed:COL.plan, 1);
                        else if (phaseB > 0) walkers.push([b, c]); }
    else if (c !== "0" && !leaving) patient(ctx, b.x, b.y+13, c==="1"?COL.ed:COL.plan, 1);
  }
  for (const [b,c] of walkers){ const q = pathPoint(b, c==="1"?"ed":"adm", ease(phaseB));
    patient(ctx, q.x, q.y, c==="1"?COL.ed:COL.plan, .95); }
  // boarding area
  const wPrev = day>0 ? S.waiting[day-1] : S.waiting[day], wNow = S.waiting[day];
  const nW = Math.round(wPrev + (wNow-wPrev)*phaseB);
  for (let i=0;i<Math.min(nW,96);i++){ const s=seatXY(i); patient(ctx, s.x, s.y, COL.wait, 1); }
  if (nW>96){ ctx.fillStyle=COL.wait; ctx.font="600 12px Inter,system-ui,sans-serif"; ctx.fillText(`+${nW-96} more`, BOARD.x+BOARD.w-70, BOARD.y+BOARD.h-10); }
  ctx.fillStyle="#8a3b33"; ctx.font="600 20px Inter,system-ui,sans-serif"; ctx.fillText(String(nW), BOARD.x+BOARD.w-48, BOARD.y+26);
  // ED visits in boxes (decorative: share of boxes busy)
  const busy = Math.min(16, Math.round(D.visits[day]/465*12));
  for (let i=0;i<busy;i++){ const bx = ED.x+16+(i%4)*68, by = ED.y+134+Math.floor(i/4)*52; patient(ctx,bx+30,by+20,"#9a6b5a",.7); }
}

// ---------------- UI ----------------
const $ = id => document.getElementById(id);
const pct = x => Math.round(x*100)+"%";
function updateText(){
  const S = D.strategies[strat];
  $("date").textContent = D.dates[day];
  $("k1").textContent = D.visits[day];
  const lentN = S.lent[day].length;
  $("k2").innerHTML = S.edBeds[day] + (lentN ? ` <small>(+${lentN} lent)</small>` : "");
  $("k3").textContent = pct(S.edOcc[day]); $("k4").textContent = pct(S.surgOcc[day]);
  $("k5").textContent = S.waiting[day]; $("k6").textContent = S.cancelled[day];
  $("day").value = day;
  const tb = document.querySelector("#cum tbody"); tb.innerHTML = "";
  for (const n of NAMES){ const s = D.strategies[n]; let w=0,c=0; for(let i=0;i<=day;i++){w+=s.waiting[i];c+=s.cancelled[i];}
    tb.insertAdjacentHTML("beforeend", `<tr class="${n===strat?"cur":""}"><td>${n}</td><td>${w.toLocaleString("en")}</td><td>${c}</td></tr>`); }
  drawSpark();
}
function drawSpark(){
  const c = $("spark"), w = c.parentElement.clientWidth-24, h = 70, r = window.devicePixelRatio||1;
  c.width = w*r; c.height = h*r; c.style.width = w+"px"; c.style.height = h+"px";
  const g = c.getContext("2d"); g.setTransform(r,0,0,r,0,0);
  const mx = Math.max(1, ...NAMES.map(n=>Math.max(...D.strategies[n].waiting)));
  const line = (arr,col,lw) => { g.beginPath(); arr.forEach((v,i)=>{const x=i/(DAYS-1)*w, y=h-4-v/mx*(h-10); i?g.lineTo(x,y):g.moveTo(x,y);}); g.strokeStyle=col; g.lineWidth=lw; g.stroke(); };
  line(D.strategies[NAMES[0]].waiting, "#9ca3af", 1.2);
  if (strat!==NAMES[0]) line(D.strategies[strat].waiting, "#d9480f", 1.6);
  const x = day/(DAYS-1)*w; g.strokeStyle="#111"; g.lineWidth=1; g.beginPath(); g.moveTo(x,0); g.lineTo(x,h); g.stroke();
}
const seg = $("strat");
NAMES.forEach(n => { const b = document.createElement("button"); b.textContent = n==="S0"?"S0 · fixed split":n==="S1"?"S1 · reactive":"S2 · forecast";
  b.dataset.n = n; if(n===strat) b.classList.add("on"); b.onclick = () => { strat=n; [...seg.children].forEach(x=>x.classList.toggle("on",x.dataset.n===n)); updateText(); render(1); }; seg.appendChild(b); });
document.querySelectorAll("#speed button").forEach(b => b.onclick = () => { speed=+b.dataset.s; document.querySelectorAll("#speed button").forEach(x=>x.classList.toggle("on",x===b)); });
$("day").max = DAYS-1;
$("day").oninput = e => { day = +e.target.value; updateText(); render(1); };
let t0 = 0;
function tick(ts){
  if (!playing) return;
  const dur = 1400/speed;
  if (!t0) t0 = ts;
  const t = Math.min(1,(ts-t0)/dur);
  render(t);
  if (t>=1){ if (day >= DAYS-1){ playing=false; $("play").textContent="▶ Play"; return; }
             day++; t0 = ts; updateText(); }
  requestAnimationFrame(tick);
}
$("play").onclick = () => { playing = !playing; $("play").textContent = playing ? "❚❚ Pause" : "▶ Play";
  if (playing){ if(day>=DAYS-1) day=0; day++; updateText(); t0=0; requestAnimationFrame(tick);} };
window.addEventListener("resize", resize);
updateText(); resize();
</script></body></html>
"""
