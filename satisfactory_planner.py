import http.server
import socketserver
import threading
import webbrowser
import socket
import sys

HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Satisfactory Planner</title>
<style>
  :root {
    --bg:#0f0f12; --panel:#141418; --fg:#e0e0e0; --gray:#999999;
    --rule:#888888; --orange:#d77757; --purple:#b1b9f9;
    --green:#7ec699; --red:#e2777a; --border:#26262c;
  }
  *{box-sizing:border-box}
  html,body{margin:0;padding:0;background:var(--bg);color:var(--fg);
    font-family:"JetBrains Mono","Cascadia Code",Consolas,monospace;
    font-size:14px;line-height:1.5}
  .container{max-width:1200px;margin:0 auto;padding:24px 24px 48px}
  .header{display:flex;align-items:center;gap:12px;padding-bottom:12px;
    border-bottom:1px solid var(--rule);margin-bottom:18px}
  .logo{color:var(--orange);font-weight:bold;font-size:18px}
  .title{font-size:16px;font-weight:bold}
  .subtitle{color:var(--gray);font-size:12px}
  .input-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:18px}
  .prompt{color:var(--orange);font-weight:bold;font-size:16px}
  label{color:var(--gray);font-size:13px}
  select,input[type="number"]{background:#1a1a1f;color:var(--fg);
    border:1px solid var(--border);border-radius:4px;padding:6px 10px;
    font-family:inherit;font-size:13px;outline:none}
  select:focus,input[type="number"]:focus{border-color:var(--orange)}
  button{background:var(--orange);color:#0f0f12;border:none;border-radius:4px;
    padding:7px 18px;font-family:inherit;font-size:13px;font-weight:bold;
    cursor:pointer;transition:background .15s}
  button:hover{background:var(--purple)}
  button.ghost{background:transparent;color:var(--gray);border:1px solid var(--border)}
  button.ghost:hover{color:var(--fg);border-color:var(--purple)}
  
  .graph-container { width: 100%; height: 65vh; min-height: 500px; overflow: auto; background: #0a0a0c; border: 1px solid var(--border); border-radius: 6px; margin-bottom: 20px; position: relative; }
  svg { display: block; }
  
  .output{background:var(--panel);border-radius:6px;padding:20px 24px;
    border:1px solid var(--border);white-space:pre-wrap;word-wrap:break-word; margin-bottom: 20px;}
  .output h2{color:var(--orange);font-size:15px;margin:20px 0 6px;font-weight:bold}
  .output h2:first-child{margin-top:0}
  .rule{color:var(--rule);font-size:12px;margin:6px 0 10px}
  .gray{color:var(--gray)} .green{color:var(--green)}
  .red{color:var(--red)} .accent{color:var(--purple)}
  .error{color:var(--red);padding:12px;border:1px solid var(--red);border-radius:4px;background:rgba(226,119,122,.08)}
  table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
  table th{text-align:left;color:var(--gray);font-weight:normal;font-size:12px;padding:4px 0;border-bottom:1px solid var(--border)}
  table th.num,table td.num{text-align:right}
  table td{padding:4px 0}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <span class="logo">▐▛███▜▌</span>
    <div>
      <div class="title">Satisfactory Production Planner</div>
      <div class="subtitle">Визуализация и расчёт цепочки производства</div>
    </div>
    <button class="ghost" style="margin-left:auto" onclick="quitServer()">Завершить</button>
  </div>

  <div class="input-row">
    <span class="prompt">❯</span>
    <label>Целевой продукт</label>
    <select id="product"></select>
    <label>Скорость (шт./мин)</label>
    <input id="rate" type="number" min="0.01" step="0.1" value="5">
    <button onclick="run()">Рассчитать и построить схему</button>
  </div>

  <div class="graph-container" id="graph-container">
    <svg id="graph" xmlns="http://www.w3.org/2000/svg"></svg>
  </div>

  <div id="output" class="output"></div>
</div>

<script>
const RECIPES = {
  "Железный слиток":   {out:1, time:2.0,  in:{"Железная руда":1},              machine:"Плавильня"},
  "Медный слиток":     {out:1, time:2.0,  in:{"Медная руда":1},                machine:"Плавильня"},
  "Железная пластина": {out:2, time:6.0,  in:{"Железный слиток":3},            machine:"Конструктор"},
  "Железный прут":     {out:1, time:4.0,  in:{"Железный слиток":1},            machine:"Конструктор"},
  "Винт":              {out:4, time:6.0,  in:{"Железный прут":1},              machine:"Конструктор"},
  "Медная проволока":  {out:2, time:4.0,  in:{"Медный слиток":1},              machine:"Конструктор"},
  "Кабель":            {out:1, time:2.0,  in:{"Медная проволока":2},           machine:"Конструктор"},
  "Бетон":             {out:1, time:4.0,  in:{"Известняк":3},                  machine:"Смеситель"},
  "Стальной слиток":   {out:1, time:4.0,  in:{"Железная руда":3,"Уголь":3},    machine:"Плавильня"},
  "Стальная балка":    {out:1, time:4.0,  in:{"Стальной слиток":4},            machine:"Конструктор"},
  "Стальная труба":    {out:1, time:6.0,  in:{"Стальной слиток":3},            machine:"Конструктор"},
  "Усиленная железная пластина": {out:1, time:12.0, in:{"Железная пластина":6,"Винт":12}, machine:"Сборщик"},
  "Ротор":             {out:1, time:15.0, in:{"Железный прут":5,"Винт":25},    machine:"Сборщик"},
  "Модульная рама":    {out:2, time:60.0, in:{"Ротор":2,"Стальная балка":12},  machine:"Сборщик"}
};
const RAW = new Set(["Железная руда","Медная руда","Известняк","Уголь","Нефть","Вода"]);

// === МАТЕМАТИКА ===
function calculate(target, rate) {
  const machines={}, resources={}, produced={}, consumed={};
  function process(item, r) {
    if (RAW.has(item) || !RECIPES[item]) { resources[item] = (resources[item]||0) + r; return; }
    const rec = RECIPES[item];
    produced[item] = (produced[item]||0) + r;
    const cycles = r / rec.out;
    const count = cycles * (rec.time/60);
    if (!machines[rec.machine]) machines[rec.machine]={count:0,recipes:new Set()};
    machines[rec.machine].count += count;
    machines[rec.machine].recipes.add(item);
    for (const [ing,qty] of Object.entries(rec.in)) {
      const ir = cycles*qty;
      consumed[ing] = (consumed[ing]||0) + ir;
      process(ing, ir);
    }
  }
  process(target, rate);
  const inter = {};
  for (const it of Object.keys(produced)) {
    if (it === target) continue;
    inter[it] = {produced: produced[it], consumed: consumed[it]||0};
  }
  return {machines, resources, intermediates: inter};
}

// === ДЕРЕВО И ВИЗУАЛИЗАЦИЯ ===
function buildTree(item, rate) {
  const node = { item, rate, children: [] };
  if (!RECIPES[item]) return node; // Сырьё
  const rec = RECIPES[item];
  const cycles = rate / rec.out;
  for (const [ing, qty] of Object.entries(rec.in)) {
    node.children.push(buildTree(ing, cycles * qty));
  }
  return node;
}

function calcWidth(node) {
  if (!node.children || node.children.length === 0) { node.width = 1; return 1; }
  let w = 0;
  for (const child of node.children) w += calcWidth(child);
  node.width = Math.max(w, 1);
  return node.width;
}

function layout(node, x, y, dx, dy) {
  node.x = x; node.y = y;
  if (!node.children || node.children.length === 0) return;
  let startX = x - (node.width - 1) * dx / 2;
  let currentX = startX;
  for (const child of node.children) {
    layout(child, currentX + (child.width - 1) * dx / 2, y + dy, dx, dy);
    currentX += child.width * dx;
  }
}

function getBounds(node) {
  let minX = node.x, maxX = node.x, minY = node.y, maxY = node.y;
  for (const child of (node.children||[])) {
    const cb = getBounds(child);
    minX = Math.min(minX, cb.minX); maxX = Math.max(maxX, cb.maxX);
    minY = Math.min(minY, cb.minY); maxY = Math.max(maxY, cb.maxY);
  }
  return {minX, maxX, minY, maxY};
}

function drawGraph(root) {
  const svg = document.getElementById("graph");
  svg.innerHTML = "";
  
  calcWidth(root);
  layout(root, 0, 0, 180, 140); // dx, dy
  
  const bounds = getBounds(root);
  const pad = 60;
  const vbX = bounds.minX - pad;
  const vbY = bounds.minY - pad;
  const vbW = (bounds.maxX - bounds.minX) + pad * 2;
  const vbH = (bounds.maxY - bounds.minY) + pad * 2;
  
  svg.setAttribute("viewBox", `${vbX} ${vbY} ${vbW} ${vbH}`);
  svg.setAttribute("width", vbW);
  svg.setAttribute("height", vbH);

  // Рисуем линии связей
  function drawLines(node) {
    for (const child of (node.children||[])) {
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      const y1 = node.y + 40, y2 = child.y - 40;
      path.setAttribute("d", `M ${node.x} ${y1} C ${node.x} ${y1+50}, ${child.x} ${y2-50}, ${child.x} ${y2}`);
      path.setAttribute("stroke", "#444"); path.setAttribute("fill", "none");
      path.setAttribute("stroke-width", "2"); svg.appendChild(path);
      
      // Текст скорости на линии
      const midX = (node.x + child.x) / 2;
      const midY = (y1 + y2) / 2;
      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      txt.setAttribute("x", midX); txt.setAttribute("y", midY);
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", "#888"); txt.setAttribute("font-size", "11");
      txt.setAttribute("font-family", "monospace");
      txt.textContent = child.rate.toFixed(1) + "/min";
      svg.appendChild(txt);
      
      drawLines(child);
    }
  }
  drawLines(root);

  // Рисуем узлы
  function drawNodes(node) {
    const isRaw = !RECIPES[node.item];
    
    // Фон блока
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", node.x - 80); rect.setAttribute("y", node.y - 40);
    rect.setAttribute("width", 160); rect.setAttribute("height", 80);
    rect.setAttribute("rx", 6);
    rect.setAttribute("fill", "#141418");
    rect.setAttribute("stroke", isRaw ? "#7ec699" : "#d77757");
    rect.setAttribute("stroke-width", "2");
    svg.appendChild(rect);
    
    // Название предмета
    const t1 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t1.setAttribute("x", node.x); t1.setAttribute("y", node.y - 16);
    t1.setAttribute("text-anchor", "middle");
    t1.setAttribute("fill", "#e0e0e0"); t1.setAttribute("font-size", "12"); t1.setAttribute("font-weight", "bold");
    t1.textContent = node.item;
    svg.appendChild(t1);
    
    // Скорость
    const t2 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t2.setAttribute("x", node.x); t2.setAttribute("y", node.y + 4);
    t2.setAttribute("text-anchor", "middle");
    t2.setAttribute("fill", "#b1b9f9"); t2.setAttribute("font-size", "13"); t2.setAttribute("font-weight", "bold");
    t2.textContent = node.rate.toFixed(2) + " / min";
    svg.appendChild(t2);
    
    // Машина
    const t3 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t3.setAttribute("x", node.x); t3.setAttribute("y", node.y + 24);
    t3.setAttribute("text-anchor", "middle");
    t3.setAttribute("font-size", "11");
    if (isRaw) {
      t3.setAttribute("fill", "#7ec699");
      t3.textContent = "Добыча (Сырьё)";
    } else {
      const rec = RECIPES[node.item];
      const cycles = node.rate / rec.out;
      const machines = cycles * (rec.time / 60);
      t3.setAttribute("fill", "#999");
      t3.textContent = `${rec.machine}: ${Math.ceil(machines - 0.001)} шт.`;
    }
    svg.appendChild(t3);
    
    for (const child of (node.children||[])) drawNodes(child);
  }
  drawNodes(root);
}

// === ОТРИСОВКА ТАБЛИЦ ===
const fmt = x => x.toLocaleString("ru-RU",{maximumFractionDigits:2});
const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function renderTables(product, rate, data) {
  let h = `<h2>📊 Сводка: ${esc(product)}</h2>`;
  h += `<div class="gray">Целевая скорость: ${fmt(rate)} шт./мин</div>`;
  h += `<div class="rule">${'─'.repeat(72)}</div>`;

  h += `<h2>⚙ Машины</h2>`;
  const mKeys = Object.keys(data.machines).sort();
  if (!mKeys.length) h += `<div class="gray">(нет данных)</div>`;
  else {
    h += `<table><thead><tr><th>Машина</th><th class="num">Кол-во (округленное)</th><th>Рецепты</th></tr></thead><tbody>`;
    for (const k of mKeys) {
      const d = data.machines[k];
      const ceil = Math.ceil(d.count - 1e-9);
      h += `<tr><td class="green">${esc(k)}</td><td class="num accent">${ceil} <span class="gray">(точно ${fmt(d.count)})</span></td><td class="gray">${esc([...d.recipes].sort().join(", "))}</td></tr>`;
    }
    h += `</tbody></table>`;
  }

  h += `<h2>⛏ Сырьё (единиц/мин)</h2>`;
  const rKeys = Object.keys(data.resources).sort((a,b)=>data.resources[b]-data.resources[a]);
  if (!rKeys.length) h += `<div class="gray">(нет)</div>`;
  else {
    h += `<table><tbody>`;
    for (const k of rKeys) h += `<tr><td>${esc(k)}</td><td class="num accent">${fmt(data.resources[k])}</td></tr>`;
    h += `</tbody></table>`;
  }
  return h;
}

function run() {
  const out = document.getElementById('output');
  const product = document.getElementById('product').value;
  const rate = parseFloat(document.getElementById('rate').value.replace(',', '.'));
  if (!(rate > 0)) { out.innerHTML = `<div class="error">Скорость должна быть положительным числом.</div>`; return; }
  if (!RECIPES[product]) { out.innerHTML = `<div class="error">Нет рецепта для «${esc(product)}».</div>`; return; }
  
  try {
    const data = calculate(product, rate);
    const tree = buildTree(product, rate);
    drawGraph(tree);
    out.innerHTML = renderTables(product, rate, data);
  } catch (e) { out.innerHTML = `<div class="error">Ошибка: ${esc(e.message)}</div>`; }
}

function quitServer() {
  fetch('/quit').finally(() => { document.body.innerHTML = `<div class="container"><div class="output"><h2>Сервер остановлен</h2></div></div>`; });
}

(function init(){
  const sel = document.getElementById('product');
  for (const n of Object.keys(RECIPES).sort()) {
    const o = document.createElement('option'); o.value = n; o.textContent = n; sel.appendChild(o);
  }
  sel.value = "Модульная рама";
  run();
  document.getElementById('rate').addEventListener('keydown', e => { if (e.key==='Enter') run(); });
})();
</script>
</body>
</html>
"""

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/quit":
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(b"bye")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path in ("/", "/index.html"):
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(HTML.encode("utf-8"))
            return
        self.send_error(404)
    def log_message(self, *_): pass

def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def main():
    port = find_free_port()
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://127.0.0.1:{port}/"
        try: print(f"Server started -> {url}")
        except Exception: pass
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try: httpd.serve_forever()
        except KeyboardInterrupt: pass

if __name__ == "__main__":
    main()
