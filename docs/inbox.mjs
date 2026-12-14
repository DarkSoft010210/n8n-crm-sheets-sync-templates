import { examples, processBatch } from "./quote.mjs";

const el = id => document.getElementById(id);
const displayMoney = amount => String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " ₽";
const labels = {accepted:"Готово", duplicate:"Повтор", conflict:"Конфликт", invalid:"Ошибка"};
const filters = {all:"Все", accepted:"Готовые", duplicate:"Повторы", review:"Проверить"};
const reasons = {
  object:"Ожидается объект заявки.",
  id:"Нужен уникальный номер заявки в формате UUID.",
  contact:"Укажите корректный тестовый адрес электронной почты.",
  lines:"Добавьте от одной до сорока позиций.",
  row:"Проверьте структуру строк с товарами.",
  sku:"Уточните артикул в строке товара.",
  duplicate_sku:"Один артикул встречается дважды. Объедините позиции.",
  quantity:"Укажите целое количество от 1 до 99.",
  price:"Проверьте цену в целых рублях.",
};
const fieldNames = {
  deal: ["Название", "Сумма", "Валюта", "Комментарий", "Источник"],
  sheet: ["Заявка", "Почта", "Позиции", "Сумма", "Валюта", "Источник"],
  airtable: ["Название", "Почта", "Бюджет", "Стадия"],
};
const accepted = new Map();
const known = new Map();
let log = [];
let last;
let active;
let group = "all";
let view = "deal";
let run = 0;
let reading = false;

function make(tag, label, cls = "") {
  const part = document.createElement(tag);
  part.textContent = label;
  part.className = cls;
  return part;
}

function download(file, contents, type) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([contents], {type}));
  link.download = file;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1500);
}

function matches(item, filter) {
  if (filter === "all") return true;
  if (filter === "review") return item.status === "conflict" || item.status === "invalid";
  return item.status === filter;
}

function inspect(item) {
  active = item;
  el("details").hidden = !active;
  if (!active) return;
  for (const button of el("events").children) {
    button.setAttribute("aria-pressed", String(button.dataset.event === String(active.number)));
  }
  el("inspector").textContent = "Событие №" + active.number;
  el("badge").textContent = labels[active.status];
  el("badge").className = "badge " + active.status;
  el("accepted").hidden = active.status !== "accepted";
  const first = accepted.get(active.id);
  el("original").hidden = !first || first === active;
  if (!el("original").hidden) {
    el("original").onclick = () => {
      group = "accepted";
      render(first);
      el("events").querySelector('[aria-pressed="true"]')?.scrollIntoView({block:"nearest"});
    };
  }
  const statusText = {
    accepted: "Поля сделки и строка таблицы подготовлены. Проверьте сумму по прайсу перед передачей.",
    duplicate: "Номер и состав совпали с событием №" + first?.number + ". Вторую сделку создавать не нужно.",
    conflict: "Номер совпал с событием №" + first?.number + ", но состав, цена или контакт отличаются. Исходные данные сохранены. Сверьте изменения с заказчиком.",
    invalid: (reasons[active.reason] || "Проверьте формат заявки.") + " В выгрузку эта запись не попадёт.",
  };
  el("explain").textContent = statusText[active.status];
  if (active.status !== "accepted") return;
  for (const button of el("destinations").children) {
    button.setAttribute("aria-pressed", String(button.dataset.view === view));
  }
  const fields = view === "sheet" ? active.sheet : Object.values(active[view].fields);
  const target = el("fields");
  target.replaceChildren();
  fields.forEach((value,i) => {
    const row = make("div", "");
    row.append(make("dt", fieldNames[view][i]), make("dd", typeof value === "number" ? displayMoney(value) : value));
    target.append(row);
  });
}

function render(selected) {
  el("summary").textContent = "Готовых заявок — " + accepted.size;
  el("amount").textContent = displayMoney([...accepted.values()].reduce((sum,item) => sum + item.amount, 0));
  el("download").disabled = !accepted.size;
  const tabs = el("filters");
  const focus = tabs.contains(document.activeElement);
  tabs.replaceChildren();
  for (const [key,label] of Object.entries(filters)) {
    const tab = make("button",label);
    tab.dataset.group = key;
    tab.setAttribute("aria-pressed",String(key === group));
    tab.append(make("span",log.filter(item => matches(item,key)).length));
    tab.onclick = () => { group = key; render(); };
    tabs.append(tab);
    if (focus && group === key) tab.focus({ preventScroll:true });
  }
  const visible = log.filter(item => matches(item,group));
  el("events").replaceChildren();
  el("blank").hidden = visible.length > 0;
  for (const row of visible) {
    const button = make("button", "", "entry");
    button.dataset.event = row.number;
    button.append(make("span","№" + row.number), make("code",row.id?.slice(0,8) ?? "—"),
      make("span", labels[row.status], "badge " + row.status),
      make("strong", row.status === "accepted" ? displayMoney(row.amount) : "—"));
    button.onclick = () => {
      inspect(row);
      if (matchMedia("(max-width: 880px)").matches) {
        el("details").focus({preventScroll:true});
        el("details").scrollIntoView({block:"start"});
      }
    };
    el("events").append(button);
  }
  el("events").scrollTop = 0;
  inspect(selected ?? visible[0]);
}

function batch(entries) {
  if (entries.length < 1 || entries.length > 500) throw new RangeError();
  if (log.length + entries.length > 2500) {
    el("warning").textContent = "В журнале помещается 2 500 событий. Скачайте таблицу и сбросьте демо.";
    return;
  }
  el("warning").textContent = "";
  const result = processBatch(entries, known);
  run += 1;
  last = entries;
  const start = log.length + 1;
  for (const row of result) {
    row.number = start + row.index;
    if (row.status === "accepted") accepted.set(row.id, row);
  }
  log = [...result, ...log];
  group = "all";
  const count = status => result.filter(item => matches(item,status)).length;
  el("last").textContent = "Пакет №" + run + ". Новых — " + count("accepted") +
    ", повторов — " + count("duplicate") + ", на проверку — " + count("review") + ".";
  render();
}

function reset() {
  log = [];
  run = 0;
  known.clear();
  accepted.clear();
  view = "deal";
  batch(examples());
}

el("repeat").onclick = () => batch(last);
el("restart").onclick = reset;
el("read").onclick = () => el("file").click();
el("file").onchange = async () => {
  const file = el("file").files[0];
  if (!file || reading) return;
  reading = true;
  for (const key of ["read","repeat","restart"]) el(key).disabled = true;
  try {
    if (file.size > 1_000_000) {
      el("warning").textContent = "Для проверки подходит файл JSON до 1 МБ.";
      return;
    }
    const raw = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
    batch(Array.isArray(raw) ? raw : [raw]);
  } catch (error) {
    el("warning").textContent = error instanceof RangeError ?
      "В пакете должно быть от 1 до 500 обращений." :
      "Файл не удалось прочитать. Проверьте формат JSON и кодировку UTF-8.";
  } finally {
    reading = false;
    el("file").value = "";
    for (const key of ["read","repeat","restart"]) el(key).disabled = false;
  }
};
for (const tab of el("destinations").children) {
  tab.onclick = () => { view = tab.dataset.view; inspect(active); };
}
el("back").onclick = () => {
  el("list").scrollIntoView({block:"start"});
  el("events").querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
};
el("json").onclick = () => download(
  view + "-" + active.id.slice(0,8) + ".json", JSON.stringify(active[view], null, 2), "application/json"
);
el("download").onclick = () => {
  const rows = [["request_id","contact","items","amount","currency","source"],
    ...[...accepted.values()].map(item => item.sheet)];
  const quote = value => '"' + String(value).replaceAll('"','""') + '"';
  const csv = rows.map(row => row.map(quote).join(";")).join("\r\n");
  download("catalogue-leads.csv","\ufeff" + csv + "\r\n","text/csv;charset=utf-8");
};
reset();
