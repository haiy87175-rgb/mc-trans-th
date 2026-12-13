const $ = (s) => document.querySelector(s);
let board = { projects: [], state: {} },
  view = "home",
  project = null,
  type = "",
  offset = 0,
  query = "",
  ticket = 0;
const E = (tag, text = "", cls = "") => {
  let n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
};
const format = (n) =>
  n >= 1073741824
    ? (n / 1073741824).toFixed(1) + " GB"
    : n >= 1048576
      ? (n / 1048576).toFixed(1) + " MB"
      : (n / 1024).toFixed(0) + " KB";
const date = (n) => new Date(n * 1000).toLocaleDateString("zh-CN");
function toast(t) {
  $("#toast").textContent = t;
  $("#toast").style.display = "block";
  setTimeout(() => ($("#toast").style.display = "none"), 3500);
}
async function api(p, d) {
  let r = await fetch(
    p,
    d
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(d),
        }
      : {},
  );
  let j = await r.json();
  if (!r.ok) throw Error(j.error || "操作未完成");
  return j;
}
async function state(key, value) {
  await api("/api/workspace", { key, value });
  board.state[key] = value;
}
function action(label, fn, cls = "") {
  let b = E("button", label, cls);
  b.onclick = () =>
    Promise.resolve()
      .then(fn)
      .catch((e) => toast(e.message));
  return b;
}
function reveal(f) {
  return api("/api/reveal", { path: f.path });
}
function projects() {
  let pins = board.state.pins || [],
    progress = board.state.progress || {};
  $("#projects").replaceChildren();
  let sorted = [...board.projects].sort(
    (a, b) => Number(pins.includes(b.id)) - Number(pins.includes(a.id)),
  );
  sorted.forEach((p, i) => {
    let card = E("article", "", "project"),
      top = E("div", "", "project-top");
    let pin = action(
      pins.includes(p.id) ? "★" : "☆",
      async () => {
        await state(
          "pins",
          pins.includes(p.id)
            ? pins.filter((x) => x !== p.id)
            : [...pins, p.id],
        );
        projects();
      },
      "pin " + (pins.includes(p.id) ? "on" : ""),
    );
    pin.title = "固定项目";
    top.append(
      pin,
      E("span", String(i + 1).padStart(2, "0"), "project-index"),
      action(p.title, () => openProject(p), "project-title"),
      E(
        "p",
        p.count.toLocaleString() + " 份资料 · " + format(p.bytes),
        "project-meta",
      ),
      E(
        "p",
        progress[p.id] || "最近更新 " + date(p.modified),
        "project-progress",
      ),
    );
    let recent = E("div", "", "recent");
    for (let f of p.recent) {
      let b = action(f.name, () => reveal(f));
      b.title = "定位：" + f.path;
      recent.append(b);
    }
    recent.append(action("进入项目 →", () => openProject(p), "enter"));
    card.append(top, recent);
    $("#projects").append(card);
  });
  $("#inboxCount").textContent = board.projects.length + " 个非空目录";
}
function openProject(p) {
  project = p;
  view = "project";
  query = "";
  $("#query").value = "";
  type = "";
  offset = 0;
  renderView();
}
function renderView() {
  ticket++;
  $("#home").hidden = view !== "home";
  $("#detail").hidden = view === "home";
  $("#heading").textContent =
    view === "home"
      ? "今天，从哪个项目开始？"
      : view === "project"
        ? project.title
        : view === "favorite"
          ? "常用资料"
          : view === "search"
            ? "搜索：" + query
            : "全部资料";
  $("#progressBox").hidden = view !== "project";
  if (view === "project")
    $("#progressText").value = (board.state.progress || {})[project.id] || "";
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  document
    .querySelectorAll("#filters button")
    .forEach((b) => b.classList.toggle("active", b.dataset.type === type));
  if (view !== "home") files();
  else projects();
}
async function files() {
  let id = ++ticket;
  try {
    let q = new URLSearchParams({
      q: query,
      type,
      offset,
      favorite: view === "favorite" ? "1" : "0",
      prefix: view === "project" ? project.prefix : "",
    });
    let d = await api("/api/files?" + q);
    if (id !== ticket) return;
    $("#resources").replaceChildren();
    $("#resultCount").textContent = d.total.toLocaleString() + " 份资料";
    for (let f of d.items) {
      let card = E("article", "", "resource");
      card.title = f.path;
      card.append(
        E("span", (f.ext || "FILE").replace(".", "").toUpperCase(), "ext"),
        E("h3", f.name),
        E("small", format(f.size) + " · " + date(f.modified)),
      );
      let controls = E("div", "", "resource-actions");
      controls.append(
        action(f.favorite ? "★ 已收藏" : "☆ 收藏", async () => {
          await api("/api/favorite", { path: f.path, value: !f.favorite });
          files();
        }),
        action("定位文件 ↗", () => reveal(f)),
      );
      card.append(controls);
      $("#resources").append(card);
    }
    if (!d.items.length)
      $("#resources").append(E("p", "暂无匹配资料", "empty"));
    $("#prev").disabled = offset === 0;
    $("#next").disabled = offset + 100 >= d.total;
  } catch (e) {
    toast(e.message);
  }
}
function todos() {
  let items = board.state.todos || [];
  $("#todoCount").textContent = items.filter((t) => !t.done).length + " 待办";
  $("#todos").replaceChildren();
  for (let item of items) {
    let row = E("label", "", "todo " + (item.done ? "done" : "")),
      c = document.createElement("input");
    c.type = "checkbox";
    c.checked = item.done;
    c.onchange = async () => {
      try {
        await state(
          "todos",
          items.map((t) => (t.id === item.id ? { ...t, done: c.checked } : t)),
        );
        todos();
      } catch (e) {
        toast(e.message);
        c.checked = item.done;
      }
    };
    row.append(c, E("span", item.text));
    $("#todos").append(row);
  }
  if (!items.length) $("#todos").append(E("p", "今天还没有待办", "empty"));
}
async function notes() {
  let rows = await api("/api/notes");
  $("#notes").replaceChildren();
  for (let n of rows.slice(0, 12)) {
    let x = E("article", "", "note");
    x.append(E("small", date(n.created)), E("p", n.body));
    $("#notes").append(x);
  }
}
document.querySelectorAll("nav button").forEach(
  (b) =>
    (b.onclick = () => {
      view = b.dataset.view;
      query = "";
      type = "";
      offset = 0;
      $("#query").value = "";
      renderView();
    }),
);
$("#back").onclick = () => {
  view = "home";
  renderView();
};
$("#search").onsubmit = (e) => {
  e.preventDefault();
  query = $("#query").value.trim();
  view = query ? "search" : "all";
  type = "";
  offset = 0;
  renderView();
};
document.querySelectorAll("#filters button").forEach(
  (b) =>
    (b.onclick = () => {
      type = b.dataset.type;
      offset = 0;
      renderView();
    }),
);
$("#prev").onclick = () => {
  offset -= 100;
  files();
};
$("#next").onclick = () => {
  offset += 100;
  files();
};
$("#inbox").onclick = () => document.querySelector('[data-view="all"]').click();
$("#saveProgress").onclick = async () => {
  try {
    await state("progress", {
      ...(board.state.progress || {}),
      [project.id]: $("#progressText").value.trim(),
    });
    toast("项目进展已保存");
  } catch (e) {
    toast(e.message);
  }
};
$("#todoForm").onsubmit = async (e) => {
  e.preventDefault();
  let text = $("#todoInput").value.trim();
  if (!text) return;
  try {
    await state("todos", [
      ...(board.state.todos || []),
      { id: Date.now(), text, done: false },
    ]);
    $("#todoInput").value = "";
    todos();
  } catch (e) {
    toast(e.message);
  }
};
$("#saveNote").onclick = async () => {
  let body = $("#noteInput").value.trim();
  if (!body) return;
  try {
    await api("/api/notes", { body });
    $("#noteInput").value = "";
    await notes();
    toast("记录已保存");
  } catch (e) {
    toast(e.message);
  }
};
let running = false;
async function poll() {
  try {
    let s = await api("/api/status");
    $("#status").textContent = s.running
      ? "正在索引 " + s.count + " 个文件"
      : s.total.toLocaleString() +
        " 个文件已收录" +
        (s.errors ? " · " + s.errors + " 项错误，可能含旧记录" : "");
    $("#scan").disabled = s.running;
    if (running && !s.running) {
      board = await api("/api/board");
      if (view === "home") projects();
    }
    running = s.running;
  } catch (e) {
    $("#status").textContent = "连接中断，请检查本地服务并刷新页面";
  }
}
$("#scan").onclick = async () => {
  try {
    await api("/api/scan", {});
    running = true;
    poll();
  } catch (e) {
    toast(e.message);
  }
};
async function init() {
  try {
    board = await api("/api/board");
    projects();
    todos();
    await notes();
    poll();
  } catch (e) {
    toast(e.message);
  }
}
init();
setInterval(poll, 5000);
