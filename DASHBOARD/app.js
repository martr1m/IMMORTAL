const SECTIONS = [
  ["overview", "Overview"],
  ["charts", "Charts"],
  ["prop", "Prop simulator"],
  ["research", "Strategy research"],
  ["journal", "Trade journal"],
  ["calendar", "Economic calendar"],
  ["health", "System health"],
];

let DATA = null;
let section = "overview";

function el(html) {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
}

function card(title, value, cls="") {
  return `<div class="card"><h3>${title}</h3><div class="v ${cls}">${value}</div></div>`;
}

function renderNav() {
  const nav = document.getElementById("nav");
  nav.innerHTML = "";
  SECTIONS.forEach(([id, label]) => {
    const b = document.createElement("button");
    b.textContent = label;
    if (id === section) b.className = "active";
    b.onclick = () => { section = id; draw(); };
    nav.appendChild(b);
  });
}

function overview() {
  const d = DATA.overview;
  return `
    <p class="note">${d.plain}</p>
    <div class="grid">
      ${card("Research market", d.market)}
      ${card("Instrument", d.instrument)}
      ${card("Session", d.session)}
      ${card("Data freshness", d.freshness)}
      ${card("Paper position", d.position)}
      ${card("Daily P&L", d.daily_pnl)}
      ${card("Weekly P&L", d.weekly_pnl)}
      ${card("Total P&L", d.total_pnl)}
      ${card("Max drawdown", d.max_dd)}
      ${card("Loss allowance", d.allowance)}
      ${card("Research status", d.status, "warn")}
      ${card("Current decision", d.decision, "bad")}
    </div>
    <p class="note">${d.decision_why}</p>
  `;
}

function charts() {
  return `
    <p class="note">No live quotes are shown. This panel lists the levels IMMORTAL EDGE can draw after you load your own chart. Historical candles are not invented here.</p>
    <div class="grid">
      ${card("VWAP", "Session, confirmed bars")}
      ${card("Opening range", "First 15 minutes")}
      ${card("Initial Balance", "First 60 minutes")}
      ${card("Prior-day levels", "Previous RTH high/low")}
      ${card("Entries/exits", "Only after confirmation")}
      ${card("News markers", "Calendar overlay only")}
    </div>
  `;
}

function prop() {
  const p = DATA.prop;
  return `
    <p class="note">${p.plain}</p>
    <div class="grid">
      ${card("Firm studied", p.firm)}
      ${card("Plan", p.plan)}
      ${card("Advertised balance", p.advertised)}
      ${card("Actual loss room", p.loss_room, "warn")}
      ${card("Profit target", p.target)}
      ${card("No-edge pass chance", p.no_edge_pass)}
      ${card("No-edge first payout", p.no_edge_payout)}
      ${card("Never-buy result", "$0")}
    </div>
  `;
}

function research() {
  const rows = DATA.research.map(r => `<tr><td>${r.id}</td><td>${r.n}</td><td>${r.mean}</td><td>${r.disp}</td></tr>`).join("");
  return `
    <p class="note">Exploratory scores only. A green number is not a qualification. Sample size below 100 cannot qualify.</p>
    <div class="tablewrap"><table><thead><tr><th>Candidate</th><th>Trades</th><th>Mean net $</th><th>Disposition</th></tr></thead><tbody>${rows}</tbody></table></div>
  `;
}

function journal() {
  const rows = DATA.journal.slice(0, 40).map(t => `<tr><td>${t.session}</td><td>${t.strategy}</td><td>${t.reason_entry}</td><td>${t.reason_exit}</td><td>${t.net_dollars.toFixed(2)}</td></tr>`).join("");
  return `
    <p class="note">Simulated proxy trades. Not a live ledger. Showing the first 40 rows of the local snapshot.</p>
    <div class="tablewrap"><table><thead><tr><th>Session</th><th>Rule</th><th>Entry reason</th><th>Exit</th><th>Net $</th></tr></thead><tbody>${rows}</tbody></table></div>
  `;
}

function calendar() {
  const rows = DATA.calendar.map(e => `<tr><td>${e.event}</td><td>${e.time}</td><td>${e.note}</td></tr>`).join("");
  return `
    <p class="note">Typical clocks, not a prediction. Actual dates must be checked on the official agency calendar before any session.</p>
    <div class="tablewrap"><table><thead><tr><th>Event</th><th>Usual time (New York)</th><th>Risk note</th></tr></thead><tbody>${rows}</tbody></table></div>
  `;
}

function health() {
  const h = DATA.health;
  return `
    <div class="grid">
      ${card("Data connection", h.data)}
      ${card("Last snapshot", h.last)}
      ${card("Missing bars", h.missing)}
      ${card("Clock", h.clock)}
      ${card("Version", h.version)}
      ${card("Mode", h.mode)}
      ${card("Emergency stop", h.stop, "ok")}
    </div>
    <p class="note">${h.plain}</p>
  `;
}

function draw() {
  renderNav();
  const app = document.getElementById("app");
  const map = {overview, charts, prop, research, journal, calendar, health};
  app.innerHTML = map[section]();
}

fetch("payload.json").then(r => r.json()).then(j => { DATA = j; draw(); }).catch(err => {
  document.getElementById("app").textContent = "Could not load payload.json. Start the dashboard with the launch script so the local server can read the file.";
});
