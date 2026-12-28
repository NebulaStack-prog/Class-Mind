"use strict";
const el = (id) => document.getElementById(id);
const put = (id, value) => {
  el(id).textContent = value;
};
const fields = {
  reward: "Сумма наград",
  discounted: "Награда с дисконтом",
  hits: "Обнаружения",
  missed: "Пропуски",
  phone_pct: "Ответы с телефоном",
  removed_pct: "Выбывшие",
  score: "Балл из 100",
};
const definitions = {
  reward: "Сумма наград за тест без дисконта. При пересчёте меняется только цена пропуска.",
  discounted: "Награда с весами 0,9 в степени номера шага с нуля при исходном штрафе.",
  hits: "Обнаруженные ответы с телефоном за тест.",
  missed: "Ответы с телефоном, которые не попали под проверку.",
  phone_pct: "Доля ответов с телефоном от фактического числа ответов.",
  removed_pct: "Доля выбывших среди 18 учеников.",
  score: "Средний итоговый балл всех 18 учеников. Выбывшие получают ноль.",
};
const fmt = (x, places = 3) =>
  (Math.abs(x) + 1e-11 < 0.5 * 10 ** -places ? 0 : x + Math.sign(x) * 1e-11)
    .toFixed(places)
    .replace(".", ",")
    .replace("-", "−");
const signed = (x) => (x + 1e-11 >= 0.0005 ? "+" : "") + fmt(x);
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const options = (id, entries) =>
  el(id).replaceChildren(...entries.map(([key, title]) => new Option(title, key)));
const pct = (field) => field.endsWith("_pct");
const labels = {
  "research.csv": "Исходные серии",
  "holdout.csv": "Проверочные серии",
  "zero.csv": "Обучение без штрафа",
};
const presets = { fast: [3000, 3, 25, 5, 0.05], full: [2000, 30, 300, 20, 0.05] };
const formIds = ["seed", "n", "train", "test", "cost"];
let batch,
  study,
  timer,
  controller,
  inspectIndex = 0;

// Same MT19937 state, 53-bit draws and indices as Python Random(1701).choices.
// Generate indices once per sample size and share them across all outcomes.
function drawGenerator() {
  const state = Uint32Array.from(input.rng);
  let i = 624;
  function word() {
    if (i === 624) {
      for (let j = 0; j < 624; j++) {
        const y = (state[j] & 0x80000000) | (state[(j + 1) % 624] & 0x7fffffff);
        state[j] = state[(j + 397) % 624] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      i = 0;
    }
    let y = state[i++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    return (y ^ (y >>> 18)) >>> 0;
  }
  return () => ((word() >>> 5) * 67108864 + (word() >>> 6)) / 9007199254740992;
}

let indices = new Uint16Array();
function interval(a) {
  const n = a.length;
  if (n < 2) return null;
  if (indices.length !== 10000 * n) {
    const random = drawGenerator();
    indices = new Uint16Array(10000 * n);
    for (let i = 0; i < indices.length; i++) indices[i] = Math.floor(random() * n);
  }
  const sample = new Float64Array(10000);
  for (let i = 0, k = 0; i < sample.length; i++) {
    let sum = 0;
    for (let j = 0; j < n; j++) sum += a[indices[k++]];
    sample[i] = sum / n;
  }
  sample.sort();
  return [sample[249], sample[9749]];
}
const ciText = (bounds) => (bounds ? bounds.map(signed).join(" … ") : "Нужны хотя бы 2 пары");

const batches = [];
function addBatch(item) {
  batches.push(item);
  el("dataset").add(new Option(item.name, batches.length - 1));
}
for (const s of input.studies) {
  const range = s.rows[0].seed + "–" + s.rows.at(-1).seed;
  const name = (labels[s.source] || s.source) + " " + range;
  const group = batches.find(
    (b) =>
      b.name === name &&
      b.list[0].test === s.test &&
      b.list[0].cost === s.cost &&
      !b.list.some((item) => item.train === s.train),
  );
  if (group) group.list.push(s);
  else addBatch({ name, list: [s] });
}
function halt() {
  clearInterval(timer);
  timer = null;
  put("replay", "Повторить анализ");
}
function selectBatch() {
  batch = batches[el("dataset").value];
  options(
    "stage",
    batch.list.map((s, i) => [i, s.train]),
  );
  el("stage").value = batch.list.length - 1;
  selectStage();
}
function selectStage() {
  halt();
  study = batch.list[el("stage").value];
  el("price").max = Math.max(0.15, study.cost);
  el("price").step = "any";
  el("price").value = study.cost;
  el("series").max = study.rows.length;
  el("series").value = study.rows.length;
  inspectIndex = 0;
  render();
}
function graph(rows, values, a, b, title, name) {
  const svg = el("graph"),
    w = Math.max(220, svg.clientWidth),
    h = svg.clientHeight;
  const top = 14,
    bottom = h - 25,
    left = w < 440 ? 47 : 56;
  const hi = Math.max(0, ...values),
    lo = Math.min(0, ...values);
  const span = hi - lo || 1,
    step = (w - left - 3) / values.length;
  const y = (x) => top + ((hi - x) / span) * (bottom - top);
  const ink = "#53657b";
  svg.replaceChildren();
  function add(tag, attrs, content) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) s.setAttribute(k, v);
    if (content !== undefined) s.textContent = content;
    svg.append(s);
    return s;
  }
  for (const x of new Set([0, hi, lo])) {
    if (x !== 0 && Math.abs(y(x) - y(0)) < 17) continue;
    add("line", { x1: left, y1: y(x), x2: w, y2: y(x), stroke: x === 0 ? "#8593a6" : "#e0e6ea" });
    add(
      "text",
      { x: left - 6, y: y(x) + 4, fill: ink, "text-anchor": "end", "font-size": 12 },
      x === 0 ? "0" : fmt(x, Math.abs(x) >= 100 ? 0 : 2),
    );
  }
  const rate = pct(el("field").value);
  const describe = (i) =>
    "Серия " +
    rows[i].seed +
    "    " +
    title +
    " " +
    fmt(a[i]) + (rate ? " %" : "") +
    "    " +
    name +
    " " +
    fmt(b[i]) + (rate ? " %" : "") +
    "    Δ " +
    signed(values[i]) + (rate ? " п. п." : "");
  const show = (i) => {
    inspectIndex = i;
    put("inspect", describe(i));
    svg.querySelectorAll(".bar").forEach((bar, j) => bar.setAttribute("opacity", i === j ? 1 : 0.8));
  };
  values.forEach((v, i) => {
    const x = left + step * i,
      bw = Math.min(42, step * 0.77);
    add("rect", {
      x: x + (step - bw) / 2,
      y: Math.min(y(v), y(0)),
      width: bw,
      height: Math.max(1, Math.abs(y(v) - y(0))),
      rx: Math.min(3, bw / 3),
      fill: Math.abs(v) < 1e-10 ? ink : v > 0 ? "#007f6b" : "#c05862",
      class: "bar",
    });
    const target = add("rect", {
      x,
      y: 0,
      width: step,
      height: bottom + 4,
      fill: "transparent",
      tabindex: 0,
      class: "mark",
      role: "img",
      "aria-label": describe(i),
    });
    for (const event of ["pointerenter", "focus", "click"])
      target.addEventListener(event, () => show(i));
    if (i % Math.ceil(51 / step) === 0) {
      add(
        "text",
        {
          x: Math.min(w - 19, Math.max(left + 12, x + step / 2)),
          y: h - 5,
          fill: ink,
          "font-size": 12,
          "text-anchor": "middle",
        },
        rows[i].seed,
      );
    }
  });
  show(Math.min(inspectIndex, rows.length - 1));
}
function selected() {
  return study.rows.slice(0, Number(el("series").value));
}
function render() {
  const rows = selected(),
    n = rows.length,
    choice = el("base").value;
  const target = choice === "memory" ? "fixed_on_D" : "D";
  const base = choice === "memory" ? "E" : choice;
  const targetName = target === "D" ? "Взаимное обучение" : "После замены";
  const field = el("field").value,
    cost = +el("price").value;
  const rescored = Math.abs(cost - study.cost) > 1e-10;
  const label = base === "E" ? "Фиксированная стратегия" : "После замены";
  const delta = (k) => mean(rows.map((r) => r[target][k] - r[base][k]));
  put(
    "heading",
    base === "E" ? "Сравнение преподавателей" : "Замена стратегии",
  );
  put(
    "meta",
    "Тестов на условие в паре – " + study.test + ". Штраф при обучении " + fmt(study.cost, 3),
  );
  put(
    "explain",
    base === "E"
      ? "При взаимном обучении учитель выбирает стратегию по Q. При фиксированной стратегии он всегда выбирает по прогнозу. Ученики обучаются отдельно в каждом режиме."
      : "В обоих условиях берём память класса и статистику проверок после взаимного обучения. После замены учитель всегда выбирает по прогнозу. Обучение во время теста отключено.",
  );
  if (target === "fixed_on_D") {
    put("heading", "Разная история обучения");
    put(
      "explain",
      "В обоих тестах учитель выбирает по прогнозу. Различается история обучения учеников и статистика проверок. Разделить вклад этих двух компонентов здесь нельзя.",
    );
  }
  put("targetName", targetName);
  put("baseName", label);
  put("count", "Пары " + n + " / " + study.rows.length);
  put("priceLabel", "Штраф при оценке " + fmt(cost, 3));
  put(
    "costNote",
    rescored
      ? "Меняется только сумма наград за прежние действия. Остальные строки, включая дисконт, сохраняют исходные значения. Для переобучения выберите «Новый опыт»."
      : "За обнаружение учитель получает 1, за каждый пропуск теряет " +
          fmt(cost, 3) +
          ".",
  );
  put("formula", fmt(delta("hits")) + " − " + fmt(cost) + " × (" + fmt(delta("missed")) + ")");
  put(
    "parts",
    "Разность обнаружений минус штраф, умноженный на разность пропусков. Получаем " +
      signed(delta("hits") - cost * delta("missed")) +
      " за контрольную. Числа округлены.",
  );
  el("metrics").replaceChildren();
  for (const [k, title] of Object.entries(fields)) {
    const value = (r) => (k === "reward" && rescored ? r.hits - cost * r.missed : r[k]);
    const a = rows.map((r) => value(r[target])),
      b = rows.map((r) => value(r[base]));
    const diff = a.map((v, i) => v - b[i]),
      ci = interval(diff),
      avg = mean(diff);
    const suffix = pct(k) ? " %" : "";
    const tr = el("metrics").insertRow();
    tr.title = definitions[k];
    const line = [
      title + (k === "reward" && rescored ? " (пересчёт)" : ""),
      fmt(mean(a)) + suffix,
      fmt(mean(b)) + suffix,
      signed(avg) + (pct(k) ? " п. п." : ""),
      ciText(ci) + (ci && pct(k) ? " п. п." : ""),
    ];
    for (const v of line) tr.insertCell().textContent = v;
    if (field !== k) continue;
    tr.className = "sel";
    put("effect", signed(avg));
    put(
      "unit",
      targetName +
        " − " +
        label +
        " · " +
        line[0] +
        (pct(k) ? ", п. п." : ""),
    );
    put("ci", ciText(ci) + (ci && pct(k) ? " п. п." : ""));
    put("axis", "Разность по сериям" + (pct(k) ? ", п. п." : ", " + line[0].toLowerCase()));
    put(
      "positive",
      targetName + " выше в " + diff.filter((x) => x > 1e-10).length + " из " + n + " пар",
    );
    const complete = n === study.rows.length && (!study.planned || n === study.planned);
    const standard =
      n === 30 &&
      ["research.csv", "holdout.csv"].includes(study.source) &&
      study.train === 300 &&
      study.test === 20 &&
      choice === "E" &&
      field === "reward" &&
      !rescored &&
      study.cost === 0.05;
    let message =
      !complete || n < 10
        ? "Это иллюстрация на части данных. Для вывода нужна полная серия."
        : ci[0] > 0
          ? "Интервал выше нуля. Средняя разность положительна."
          : ci[1] < 0
            ? "Интервал ниже нуля. Средняя разность отрицательна."
            : "Интервал включает ноль. Направление различия не установлено.";
    if (standard && ci[0] > 0)
      message = "Интервал выше нуля. Эти серии поддерживают основную гипотезу модели.";
    if (complete && n < 10)
      message = "Короткий опыт показывает работу модели. Для устойчивой оценки нужно больше пар.";
    put("meaning", message);
    graph(rows, diff, a, b, targetName, label);
  }
}

function download() {
  const keys = Object.keys(fields);
  const items = [["seed", "train", "test", "policy", ...keys, "miss_cost"]];
  for (const r of selected()) {
    for (const name of ["D", "E", "fixed_on_D"])
      items.push([r.seed, study.train, study.test, name, ...keys.map((k) => r[name][k]), study.cost]);
  }
  const csv = "\ufeff" + items.map((row) => row.join(";")).join("\r\n") + "\r\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = "classmind-" + study.rows[0].seed + "-" + study.train + "-" + study.cost + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function busy(on) {
  halt();
  for (const id of [...formIds, "go", "fast", "full", "dataset", "stage", "series", "replay", "all"])
    el(id).disabled = on;
  el("stop").hidden = el("progress").hidden = !on;
}
async function runServer(params, signal, receive) {
  const response = await fetch("/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal: signal,
    body: JSON.stringify(params),
  });
  if (!response.ok)
    throw Error(
      response.status === 409
        ? "Предыдущий расчёт ещё завершается. Повторите через несколько секунд."
        : "Проверьте параметры опыта.",
    );
  const reader = response.body.getReader(),
    decoder = new TextDecoder();
  let pending = "";
  while (true) {
    const part = await reader.read();
    if (part.done) break;
    pending += decoder.decode(part.value, { stream: true });
    const lines = pending.split("\n");
    pending = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);

      if (event.done) return;
      receive(event);
    }
  }
  throw Error("Расчёт прерван. Проверьте окно Python.");
}

async function runBrowser(params, signal, receive) {
  const blob = new Blob([input.worker], { type: "text/javascript" });
  const url = URL.createObjectURL(blob);
  let worker;
  try {
    worker = new Worker(url);
    await new Promise((resolve, reject) => {
      const fail = (details) => {
        console.error(details);
        reject(
          Error(
            "Не удалось запустить модель в браузере. Проверьте доступ к jsDelivr или запустите Research.cmd.",
          ),
        );
      };
      signal.addEventListener("abort", () => reject(signal.reason), { once: true });
      worker.onerror = fail;
      worker.onmessage = ({ data }) => {
        if (data.error) return fail(data.error);
        if (data.done) return resolve();
        try {
          receive(data);
        } catch (err) {
          reject(err);
        }
      };
      worker.postMessage({ params, modules: input.modules });
    });
  } finally {
    worker?.terminate();
    URL.revokeObjectURL(url);
  }
}

async function run(e) {
  e.preventDefault();
  const [seed, count, train, test, cost] = formIds.map((id) => +el(id).value);
  const s = { train, test, cost, source: "live", planned: count, rows: [] };
  controller = new AbortController();
  busy(true);
  el("progress").value = 0;
  put("status", input.live ? "Запуск модели…" : "Загрузка Python в браузере…");
  try {
    const execute = input.live ? runServer : runBrowser;
    await execute({ seed, count, train, test, cost }, controller.signal, (event) => {
      if (event.row) {
        s.rows.push(event.row);
        if (s.rows.length === 1) {
          addBatch({
            name:
              "Опыт " +
              (batches.filter((b) => b.list[0].source === "live").length + 1) +
              ". Номер серии " +
              seed,
            list: [s],
          });
          el("dataset").value = batches.length - 1;
          selectBatch();
        } else {
          el("series").max = s.rows.length;
          el("series").value = s.rows.length;
          render();
        }
      } else {
        el("progress").value = (s.rows.length + event.step / (train + 1)) / count;
        put(
          "status",
          "Пара " +
            (s.rows.length + 1) +
            " из " +
            count +
            ". Номер серии " +
            event.seed +
            " · " +
            (event.step === train ? "тестирование" : "обучение " + event.step + " / " + train) +
            (s.rows.length === 0 ? ". До завершения первой пары ниже виден прошлый набор." : ""),
        );
      }
    });
    if (s.rows.length !== count) throw Error("Расчёт прерван до последней пары.");
    put("status", "Готово. Пар в новом опыте – " + count + ". Сохраните CSV до закрытия страницы.");
  } catch (error) {
    put(
      "status",
      (error.name === "AbortError" ? "Остановлено." : error.message) +
        " Готовых пар – " +
        s.rows.length +
        ".",
    );
  } finally {
    busy(false);
    controller = null;
  }
}
options("field", Object.entries(fields));
el("dataset").onchange = selectBatch;
el("stage").onchange = selectStage;
for (const id of ["field", "base", "series", "price"])
  el(id).oninput = () => {
    halt();
    if (id === "price") {
      el("price").value = Math.round(+el("price").value * 1000) / 1000;
      el("field").value = "reward";
    }
    render();
  };
el("restore").onclick = () => {
  el("price").value = study.cost;
  render();
};
el("all").onclick = () => {
  halt();
  el("series").value = study.rows.length;
  render();
};
el("replay").onclick = () => {
  if (timer) {
    halt();
    return;
  }
  el("series").value = 1;
  put("replay", "Остановить");
  render();
  timer = setInterval(
    () => {
      if (+el("series").value < study.rows.length) el("series").value = +el("series").value + 1;
      render();
      if (+el("series").value === study.rows.length) halt();
    },
    Math.max(110, Math.min(500, 7500 / study.rows.length)),
  );
};
el("save").onclick = download;
el("new").onclick = () => {
  el("runbox").hidden = !el("runbox").hidden;
  el("new").setAttribute("aria-expanded", String(!el("runbox").hidden));
  if (!el("runbox").hidden) el("runbox").scrollIntoView({ block: "start" });
};
el("offline").hidden = input.live;

el("runform").onsubmit = run;
el("stop").onclick = () => controller?.abort();
for (const [id, values] of Object.entries(presets))
  el(id).onclick = () => formIds.forEach((key, i) => (el(key).value = values[i]));
selectBatch();
window.addEventListener("resize", render);
