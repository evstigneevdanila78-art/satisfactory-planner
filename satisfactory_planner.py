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
    font-family:"JetBrains Mono","Cascadia Code","Fira Code",Consolas,monospace;
    font-size:14px;line-height:1.5}
  .container{max-width:1000px;margin:0 auto;padding:24px 24px 48px}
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
  .output{background:var(--panel);border-radius:6px;padding:20px 24px;
    min-height:300px;border:1px solid var(--border);white-space:pre-wrap;word-wrap:break-word}
  .output h2{color:var(--orange);font-size:15px;margin:20px 0 6px;font-weight:bold}
  .output h2:first-child{margin-top:0}
  .rule{color:var(--rule);font-size:12px;margin:6px 0 10px}
  .gray{color:var(--gray)} .green{color:var(--green)}
  .red{color:var(--red)} .accent{color:var(--purple)}
  .error{color:var(--red);padding:12px;border:1px solid var(--red);
    border-radius:4px;background:rgba(226,119,122,.08)}
  table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
  table th{text-align:left;color:var(--gray);font-weight:normal;font-size:12px;
    padding:4px 0;border-bottom:1px solid var(--border)}
  table th.num,table td.num{text-align:right}
  table td{padding:4px 0}
  .footer{margin-top:24px;padding-top:12px;border-top:1px solid var(--rule);
    color:var(--gray);font-size:12px;display:flex;justify-content:space-between}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <span class="logo">▐▛███▜▌</span>
    <div>
      <div class="title">Satisfactory Production Planner</div>
      <div class="subtitle">Claude Code Style · локальный оффлайн-планировщик</div>
    </div>
  </div>

  <div class="input-row">
    <span class="prompt">❯</span>
    <label>Целевой продукт</label>
    <select id="product"></select>
    <label>Скорость (шт./мин)</label>
    <input id="rate" type="number" min="0.01" step="0.1" value="2">
    <button onclick="run()">Рассчитать</button>
    <button class="ghost" onclick="quitServer()">Завершить</button>
  </div>

  <div id="output" class="output"></div>

  <div class="footer">
    <span>Локальный сервер · 127.0.0.1</span>
    <span>Расчёт по встроенной базе рецептов</span>
  </div>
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
  "Ротор":             {out:1, time:15.0, in:{"Железный прут":5,"Винт":25},    machine:"Сборщик"},
  "Модульная рама":    {out:2, time:60.0, in:{"Ротор":2,"Стальная балка":12},  machine:"Сборщик"}
};
const RAW = new Set(["Железная руда","Медная руда","Известняк","Уголь","Нефть","Вода"]);

function calculate(target, rate) {
  const machines={}, resources={}, produced={}, consumed={};
  function process(item, r) {
    if (RAW.has(item) || !RECIPES[item]) {
      resources[item] = (resources[item]||0) + r; return;
    }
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

const fmt = x => x.toLocaleString("ru-RU",{maximumFractionDigits:2});
const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function render(product, rate, data) {
  let h = `<h2>❯ План производства: ${esc(product)}</h2>`;
  h += `<div class="gray">Целевая скорость: ${fmt(rate)} шт./мин</div>`;
  h += `<div class="rule">${'─'.repeat(72)}</div>`;

  h += `<h2>⚙ Машины</h2>`;
  const mKeys = Object.keys(data.machines).sort();
  if (!mKeys.length) h += `<div class="gray">(нет данных)</div>`;
  else {
    h += `<table><thead><tr><th>Машина</th><th class="num">Кол-во</th><th>Рецепты</th></tr></thead><tbody>`;
    for (const k of mKeys) {
      const d = data.machines[k];
      const ceil = Math.ceil(d.count - 1e-9);
      h += `<tr>
        <td class="green">${esc(k)}</td>
        <td class="num accent">${ceil} <span class="gray">(точно ${fmt(d.count)})</span></td>
        <td class="gray">${esc([...d.recipes].sort().join(", "))}</td>
      </tr>`;
    }
    h += `</tbody></table>`;
  }

  h += `<h2>⛏ Сырьё (единиц/мин)</h2>`;
  const rKeys = Object.keys(data.resources).sort((a,b)=>data.resources[b]-data.resources[a]);
  if (!rKeys.length) h += `<div class="gray">(нет)</div>`;
  else {
    h += `<table><tbody>`;
    for (const k of rKeys)
      h += `<tr><td>${esc(k)}</td><td class="num accent">${fmt(data.resources[k])}</td></tr>`;
    h += `</tbody></table>`;
  }

  h += `<h2>🔄 Промежуточные продукты</h2>`;
  const iKeys = Object.keys(data.intermediates).sort();
  if (!iKeys.length) h += `<div class="gray">(нет)</div>`;
  else {
    h += `<table><thead><tr><th>Продукт</th><th class="num">Производство</th><th class="num">Потребление</th><th></th></tr></thead><tbody>`;
    for (const k of iKeys) {
      const d = data.intermediates[k];
      const def = d.consumed > d.produced + 1e-6;
      h += `<tr>
        <td>${esc(k)}</td>
        <td class="num">${fmt(d.produced)}</td>
        <td class="num">${fmt(d.consumed)}</td>
        <td class="red">${def?'⚠ дефицит':''}</td>
      </tr>`;
    }
    h += `</tbody></table>`;
  }

  h += `<div class="rule" style="margin-top:18px">${'─'.repeat(72)}</div>`;
  h += `<div class="green">Расчёт завершён.</div>`;
  return h;
}

function run() {
  const out = document.getElementById('output');
  const product = document.getElementById('product').value;
  const rate = parseFloat(document.getElementById('rate').value.replace(',', '.'));
  if (!(rate > 0)) { out.innerHTML = `<div class="error">Скорость должна быть положительным числом.</div>`; return; }
  if (!RECIPES[product]) { out.innerHTML = `<div class="error">Нет рецепта для «${esc(product)}».</div>`; return; }
  try { out.innerHTML = render(product, rate, calculate(product, rate)); }
  catch (e) { out.innerHTML = `<div class="error">Ошибка: ${esc(e.message)}</div>`; }
}

function quitServer() {
  fetch('/quit').finally(() => {
    document.body.innerHTML = `<div class="container"><div class="output"><h2>Сервер остановлен</h2><div class="gray">Можно закрыть вкладку.</div></div></div>`;
  });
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
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"bye")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML.encode("utf-8"))
            return
        self.send_error(404)

    def log_message(self, *_):
        pass


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    port = find_free_port()
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://127.0.0.1:{port}/"
        try: print(f"Satisfactory Planner -> {url}")
        except Exception: pass
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()