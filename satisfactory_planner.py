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
    font-family:"JetBrains Mono",Consolas,monospace;font-size:14px;line-height:1.5}
  .container{max-width:1400px;margin:0 auto;padding:20px}
  .header{display:flex;align-items:center;gap:12px;padding-bottom:12px;
    border-bottom:1px solid var(--rule);margin-bottom:16px}
  .logo{color:var(--orange);font-weight:bold;font-size:18px}
  .title{font-size:16px;font-weight:bold}
  .subtitle{color:var(--gray);font-size:12px}
  .input-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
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
  
  /* Контейнер для графа: фиксированная высота с прокруткой */
  .graph-wrapper { width: 100%; height: 60vh; min-height: 400px; position: relative; 
    background: #0a0a0c; border: 1px solid var(--border); border-radius: 6px; 
    overflow: auto; margin-bottom: 16px; }
  
  /* Сам SVG: растягивается по содержимому, но контейнер скроллит */
  #graph { display: block; margin: auto; overflow: visible; }
  
  .output{background:var(--panel);border-radius:6px;padding:16px;
    border:1px solid var(--border);white-space:pre-wrap;word-wrap:break-word}
  .output h2{color:var(--orange);font-size:14px;margin:14px 0 6px;font-weight:bold}
  .rule{color:var(--rule);font-size:12px;margin:6px 0 10px}
  .gray{color:var(--gray)} .green{color:var(--green)}
  .red{color:var(--red)} .accent{color:var(--purple)}
  .error{color:var(--red);padding:12px;border:1px solid var(--red);border-radius:4px;background:rgba(226,119,122,.08)}
  table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:13px}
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
      <div class="title">Satisfactory Production Planner (Full DB)</div>
      <div class="subtitle">Полная база рецептов 1.0 · Исправленная визуализация</div>
    </div>
    <button class="ghost" style="margin-left:auto" onclick="quitServer()">Завершить</button>
  </div>

  <div class="input-row">
    <span class="prompt">❯</span>
    <label>Целевой продукт</label>
    <select id="product" style="max-width: 300px;"></select>
    <label>Скорость (шт./мин)</label>
    <input id="rate" type="number" min="0.01" step="0.1" value="10">
    <button onclick="run()">Рассчитать и построить схему</button>
    <span id="status" class="gray" style="font-size:12px; margin-left:auto;"></span>
  </div>

  <div class="graph-wrapper" id="graph-wrapper">
    <svg id="graph" xmlns="http://www.w3.org/2000/svg"></svg>
  </div>

  <div id="output" class="output"></div>
</div>

<script>
let RECIPES = {};     // Хранилище всех рецептов: { "Product": [ {out:1, time:2, in:{...}, machine:"..."}, ... ] }
let RAW_MATERIALS = new Set();

// 1. Загрузка полной базы рецептов
async function loadRecipes() {
  const status = document.getElementById('status');
  status.textContent = "Загрузка базы рецептов...";
  try {
    // Используем открытый репозиторий с актуальным Docs.json для 1.0
    const res = await fetch('https://raw.githubusercontent.com/dmryabov/satisfactory-docs-files/master/Files/current-en-US.json');
    if (!res.ok) throw new Error("Не удалось скачать JSON");
    const data = await res.json();
    
    // Парсинг Docs.json
    const rawRecipes = [];
    const itemNames = {};
    
    // Сначала собираем названия предметов
    for (const [key, item] of Object.entries(data)) {
      if (item.ClassName && item.Name) itemNames[item.ClassName] = item.Name;
    }

    for (const [key, recipe] of Object.entries(data)) {
      if (!recipe.ClassName || !recipe.ClassName.startsWith("Recipe_") || !recipe.mIngredients) continue;
      
      const machineClass = recipe.mProducedIn ? recipe.mProducedIn[0] : "Constructor";
      let machineName = itemNames[machineClass] || machineClass.replace("Build_", "").replace("_C", "");
      
      const inputs = {};
      recipe.mIngredients.forEach(ing => {
        const name = itemNames[ing.ItemClass] || ing.ItemClass.replace("Desc_", "").replace("_C", "");
        inputs[name] = ing.Amount;
      });
      
      const products = {};
      recipe.mProduct.forEach(prod => {
        const name = itemNames[prod.ItemClass] || prod.ItemClass.replace("Desc_", "").replace("_C", "");
        products[name] = prod.Amount;
      });

      // Нам нужен только один основной продукт
      const mainProduct = Object.keys(products)[0];
      if (!mainProduct) continue;

      const recObj = {
        id: key,
        name: recipe.Name || key,
        machine: machineName,
        time: recipe.mManufactoringDuration,
        in: inputs,
        out: products[mainProduct],
        product: mainProduct
      };
      
      if (!RECIPES[mainProduct]) RECIPES[mainProduct] = [];
      RECIPES[mainProduct].push(recObj);
    }
    
    // Добавляем сырье (то, что не производится)
    RAW_MATERIALS = new Set(["Iron Ore", "Copper Ore", "Limestone", "Coal", "Caterium Ore", "Raw Quartz", "Sulfur", "Crude Oil", "Water", "Bauxite", "SAM", "Nitrogen Gas", "Iron Ingot", "Copper Ingot"]);
    
    status.textContent = `Загружено ${Object.values(RECIPES).flat().length} рецептов.`;
    populateProducts();
    run(); // Автоматический запуск с дефолтным продуктом
  } catch (e) {
    status.innerHTML = `<span class="red">Ошибка загрузки: ${e.message}. Используется резервный минимум.</span>`;
    loadFallbackRecipes();
    populateProducts();
    run();
  }
}

function loadFallbackRecipes() {
  const r = [
    {product:"Iron Ingot", machine:"Smelter", time:2.0, in:{"Iron Ore":1}, out:1},
    {product:"Iron Plate", machine:"Constructor", time:6.0, in:{"Iron Ingot":3}, out:2},
    {product:"Iron Rod", machine:"Constructor", time:4.0, in:{"Iron Ingot":1}, out:1},
    {product:"Screw", machine:"Constructor", time:6.0, in:{"Iron Rod":1}, out:4},
    {product:"Modular Frame", machine:"Assembler", time:60.0, in:{"Reinforced Iron Plate":3, "Iron Rod":12}, out:2},
    {product:"Reinforced Iron Plate", machine:"Assembler", time:12.0, in:{"Iron Plate":6, "Screw":12}, out:1},
    {product:"Copper Ingot", machine:"Smelter", time:2.0, in:{"Copper Ore":1}, out:1},
    {product:"Wire", machine:"Constructor", time:4.0, in:{"Copper Ingot":1}, out:2},
    {product:"Cable", machine:"Constructor", time:2.0, in:{"Wire":2}, out:1},
    {product:"Steel Ingot", machine:"Foundry", time:4.0, in:{"Iron Ore":3, "Coal":3}, out:1},
    {product:"Steel Beam", machine:"Constructor", time:4.0, in:{"Steel Ingot":4}, out:1},
    {product:"Steel Pipe", machine:"Constructor", time:6.0, in:{"Steel Ingot":3}, out:1},
    {product:"Rotor", machine:"Assembler", time:15.0, in:{"Iron Rod":5, "Screw":25}, out:1},
  ];
  for (const rec of r) {
    if (!RECIPES[rec.product]) RECIPES[rec.product] = [];
    RECIPES[rec.product].push(rec);
  }
}

function populateProducts() {
  const sel = document.getElementById('product');
  sel.innerHTML = '';
  const products = Object.keys(RECIPES).sort();
  for (const p of products) {
    const o = document.createElement('option'); o.value = p; o.textContent = p; sel.appendChild(o);
  }
  if (products.includes("Modular Frame")) sel.value = "Modular Frame";
  else if (products.length) sel.value = products[0];
}

// 2. Математика
function calculate(target, rate) {
  const machines = {}, resources = {};
  const producedMap = {}, consumedMap = {};
  
  function process(item, r) {
    if (RAW_MATERIALS.has(item) || !RECIPES[item] || RECIPES[item].length === 0) {
      resources[item] = (resources[item] || 0) + r;
      return;
    }
    // Выбираем первый рецепт (или можно было бы дать выбор)
    const rec = RECIPES[item][0]; 
    
    producedMap[item] = (producedMap[item] || 0) + r;
    const cycles = r / rec.out;
    const count = cycles * (rec.time / 60);
    
    if (!machines[rec.machine]) machines[rec.machine] = { count: 0, recipes: new Set() };
    machines[rec.machine].count += count;
    machines[rec.machine].recipes.add(item);
    
    for (const [ing, qty] of Object.entries(rec.in)) {
      const ir = cycles * qty;
      consumedMap[ing] = (consumedMap[ing] || 0) + ir;
      process(ing, ir);
    }
  }
  
  process(target, rate);
  
  // Промежуточные
  const inter = {};
  for (const it of Object.keys(producedMap)) {
    if (it === target) continue;
    inter[it] = { produced: producedMap[it], consumed: consumedMap[it] || 0 };
  }
  
  return { machines, resources, intermediates: inter };
}

// 3. Визуализация (ИСПРАВЛЕНО)
function buildTree(item, rate) {
  const node = { item, rate, children: [] };
  if (RAW_MATERIALS.has(item) || !RECIPES[item] || RECIPES[item].length === 0) return node;
  
  const rec = RECIPES[item][0];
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
  for (const child of (node.children || [])) {
    const cb = getBounds(child);
    minX = Math.min(minX, cb.minX); maxX = Math.max(maxX, cb.maxX);
    minY = Math.min(minY, cb.minY); maxY = Math.max(maxY, cb.maxY);
  }
  return { minX, maxX, minY, maxY };
}

function drawGraph(root) {
  const svg = document.getElementById("graph");
  svg.innerHTML = "";
  
  calcWidth(root);
  layout(root, 0, 0, 200, 150); // Шаг X, Y между блоками
  
  const bounds = getBounds(root);
  const pad = 80;
  const vbX = bounds.minX - pad;
  const vbY = bounds.minY - pad;
  const vbW = (bounds.maxX - bounds.minX) + pad * 2;
  const vbH = (bounds.maxY - bounds.minY) + pad * 2;
  
  // Задаем viewBox, чтобы граф помещался и центрировался
  svg.setAttribute("viewBox", `${vbX} ${vbY} ${vbW} ${vbH}`);
  svg.setAttribute("width", vbW);
  svg.setAttribute("height", vbH);
  
  // Отрисовка линий
  function drawLines(node) {
    for (const child of (node.children || [])) {
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      const y1 = node.y + 45, y2 = child.y - 45;
      path.setAttribute("d", `M ${node.x} ${y1} C ${node.x} ${y1 + 60}, ${child.x} ${y2 - 60}, ${child.x} ${y2}`);
      path.setAttribute("stroke", "#555"); path.setAttribute("fill", "none");
      path.setAttribute("stroke-width", "2"); svg.appendChild(path);
      
      const midX = (node.x + child.x) / 2;
      const midY = (y1 + y2) / 2;
      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      txt.setAttribute("x", midX); txt.setAttribute("y", midY);
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", "#888"); txt.setAttribute("font-size", "12");
      txt.setAttribute("font-family", "monospace");
      txt.textContent = child.rate.toFixed(1) + "/min";
      svg.appendChild(txt);
      
      drawLines(child);
    }
  }
  drawLines(root);
  
  // Отрисовка блоков
  function drawNodes(node) {
    const isRaw = RAW_MATERIALS.has(node.item) || !RECIPES[node.item] || RECIPES[node.item].length === 0;
    
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", node.x - 90); rect.setAttribute("y", node.y - 45);
    rect.setAttribute("width", 180); rect.setAttribute("height", 90);
    rect.setAttribute("rx", 8);
    rect.setAttribute("fill", "#141418");
    rect.setAttribute("stroke", isRaw ? "#7ec699" : "#d77757");
    rect.setAttribute("stroke-width", "2");
    svg.appendChild(rect);
    
    const t1 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t1.setAttribute("x", node.x); t1.setAttribute("y", node.y - 20);
    t1.setAttribute("text-anchor", "middle");
    t1.setAttribute("fill", "#e0e0e0"); t1.setAttribute("font-size", "13"); t1.setAttribute("font-weight", "bold");
    t1.textContent = node.item.length > 18 ? node.item.slice(0, 16) + "..." : node.item;
    svg.appendChild(t1);
    
    const t2 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t2.setAttribute("x", node.x); t2.setAttribute("y", node.y + 4);
    t2.setAttribute("text-anchor", "middle");
    t2.setAttribute("fill", "#b1b9f9"); t2.setAttribute("font-size", "14"); t2.setAttribute("font-weight", "bold");
    t2.textContent = node.rate.toFixed(2) + " / min";
    svg.appendChild(t2);
    
    const t3 = document.createElementNS("http://www.w3.org/2000/svg", "text");
    t3.setAttribute("x", node.x); t3.setAttribute("y", node.y + 28);
    t3.setAttribute("text-anchor", "middle");
    t3.setAttribute("font-size", "11");
    if (isRaw) {
      t3.setAttribute("fill", "#7ec699"); t3.textContent = "Добыча (Сырьё)";
    } else {
      const rec = RECIPES[node.item][0];
      const cycles = node.rate / rec.out;
      const machines = cycles * (rec.time / 60);
      t3.setAttribute("fill", "#999");
      t3.textContent = `${rec.machine}: ${Math.ceil(machines - 0.001)} шт.`;
    }
    svg.appendChild(t3);
    
    for (const child of (node.children || [])) drawNodes(child);
  }
  drawNodes(root);
}

// 4. Таблицы
const fmt = x => x.toLocaleString("ru-RU", { maximumFractionDigits: 2 });
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function renderTables(product, rate, data) {
  let h = `<h2>📊 Сводка: ${esc(product)} (${fmt(rate)} шт./мин)</h2>`;
  
  h += `<h2>⚙ Машины</h2>`;
  const mKeys = Object.keys(data.machines).sort();
  if (!mKeys.length) h += `<div class="gray">(нет данных)</div>`;
  else {
    h += `<table><thead><tr><th>Машина</th><th class="num">Кол-во</th><th>Рецепты</th></tr></thead><tbody>`;
    for (const k of mKeys) {
      const d = data.machines[k];
      const ceil = Math.ceil(d.count - 1e-9);
      h += `<tr><td class="green">${esc(k)}</td><td class="num accent">${ceil} <span class="gray">(${fmt(d.count)})</span></td><td class="gray">${esc([...d.recipes].sort().join(", "))}</td></tr>`;
    }
    h += `</tbody></table>`;
  }

  h += `<h2>⛏ Сырьё (единиц/мин)</h2>`;
  const rKeys = Object.keys(data.resources).sort((a, b) => data.resources[b] - data.resources[a]);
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
  
  if (!(rate > 0)) { out.innerHTML = `<div class="error">Скорость должна быть > 0.</div>`; return; }
  if (!RECIPES[product]) { out.innerHTML = `<div class="error">Нет рецепта для «${esc(product)}».</div>`; return; }
  
  try {
    const data = calculate(product, rate);
    const tree = buildTree(product, rate);
    drawGraph(tree);
    out.innerHTML = renderTables(product, rate, data);
  } catch (e) {
    out.innerHTML = `<div class="error">Ошибка: ${esc(e.message)}</div>`;
  }
}

function quitServer() {
  fetch('/quit').finally(() => { document.body.innerHTML = `<div class="container"><div class="output"><h2>Сервер остановлен</h2></div></div>`; });
}

document.getElementById('rate').addEventListener('keydown', e => { if (e.key === 'Enter') run(); });
loadRecipes();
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
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try: httpd.serve_forever()
        except KeyboardInterrupt: pass

if __name__ == "__main__":
    main()
