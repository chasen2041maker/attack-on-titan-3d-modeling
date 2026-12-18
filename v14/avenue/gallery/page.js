"use strict";
const $ = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const data = JSON.parse($("#data").textContent);
const views = data.walk.map((view) => ({
  title: view.number + " · " + view.name,
  source: view.frame,
}));
const shots = data.shots;
const dialog = $("dialog"),
  canvas = $("#canvas"),
  full = $("#full");
let photoIndex = 0,
  walkIndex = Math.max(
    0,
    views.findIndex((row) => row.source),
  );
let zoom = 1,
  shiftX = 0,
  shiftY = 0,
  start = null;
const count = (n) => String(n).padStart(2, "0");
const limit = (number, range) => Math.min(range, Math.max(-range, number));
const walkTab = () => location.hash === "#walk";
const current = () => (walkTab() ? views[walkIndex] : shots[photoIndex]);

function add(parent, type, label) {
  const element = document.createElement(type);
  element.textContent = label;
  parent.append(element);
  return element;
}

function configurePicture(button, image) {
  const failure = button.nextElementSibling;
  image.onerror = () => {
    button.hidden = true;
    failure.hidden = false;
  };
  image.onload = () => {
    button.hidden = false;
    failure.hidden = true;
  };
  failure.querySelector("button").onclick = () => {
    image.src = image.src;
  };
}
function thumb(row, index, walk) {
  const button = add(walk ? $("#walk-views") : $("#photos"), "button", "");
  button.className = "thumb";
  if (row.source) {
    const image = add(button, "img", "");
    image.alt = "";
    image.src = row.source;
  } else button.disabled = true;
  if (row.preview) add(button, "em", "小样");
  add(button, "span", row.title);
  button.onclick = () => {
    if (walk) showWalk(index);
    else showPhoto(index);
    ensureVisible();
  };
}

function ensureVisible() {
  const figure = walkTab() ? $("#walk-figure") : $("#images");
  if (figure.getBoundingClientRect().top < 0)
    figure.scrollIntoView({ block: "start" });
}
function mark(selector, index) {
  all(selector).forEach((button, i) =>
    button.setAttribute("aria-pressed", i === index),
  );
}
function place(pin, shot) {
  const [x, y] = shot.position_m || [];
  const box = pin.ownerSVGElement.viewBox.baseVal;
  const inside =
    x > box.x && x < box.x + box.width && -y > box.y && -y < box.y + box.height;
  pin.style.display = inside ? "" : "none";
  if (!inside) return;
  const target = shot.target_m;
  const angle = target
    ? (Math.atan2(target[0] - x, target[1] - y) * 180) / Math.PI
    : 0;
  pin.querySelector("use").style.display = target ? "" : "none";
  pin.setAttribute(
    "transform",
    "translate(" + x + " " + -y + ") rotate(" + angle + ")",
  );
}
function route(shot) {
  place($("#pin"), shot);
  place($("#location"), shot);
  const p = shot.position_m,
    target = shot.target_m;
  let label = "";
  if (p && target) {
    const names = ["北", "东北", "东", "东南", "南", "西南", "西", "西北"];
    const angle = Math.atan2(target[0] - p[0], target[1] - p[1]);
    label = "朝" + names[(Math.round((angle * 4) / Math.PI) + 8) % 8] + "拍摄";
  }
  const visible = all(".pin").some((pin) => pin.style.display !== "none");
  $("#direction").textContent = visible
    ? label
    : p
      ? "机位在图外"
      : "未记录位置";
  $(".key").textContent = visible
    ? "点地名切换视角。红标指向取景方向。"
    : label;
  all("[data-zone]").forEach((button) => {
    button.setAttribute("aria-pressed", button.dataset.zone === shot.zone);
  });
}
function record(shot) {
  const facts = $("#facts");
  facts.replaceChildren();
  const fact = (label) => add(facts, "span", label);
  fact(shot.key);
  fact(shot.width + " × " + shot.height + " px");
  if (shot.position_m)
    fact(
      "机位坐标 " + shot.position_m.map((v) => v.toFixed(2)).join(" / ") + " m",
    );
  if (shot.lens_mm) fact("焦距 " + shot.lens_mm + " mm");
  if (shot.sun_altitude_deg != null)
    fact("太阳高度角 " + shot.sun_altitude_deg + "°");
  if (shot.sun_azimuth_deg != null)
    fact("方位角 " + shot.sun_azimuth_deg + "°");
  if (shot.engine) fact(shot.engine);
  if (shot.device) fact(shot.device);
  if (shot.samples) fact("采样上限 " + shot.samples);
  if (shot.threshold != null)
    fact("噪声阈值 " + Number(shot.threshold.toPrecision(4)));
  if (shot.seconds != null) fact("耗时 " + shot.seconds.toFixed(1) + " 秒");
  $("#metadata").hidden = !shot.meta;
  if (shot.meta) $("#metadata").href = shot.meta;
}
function showPhoto(index) {
  photoIndex = index;
  const shot = shots[index];
  $("#main").alt = shot.title;
  $("#main").src = shot.source;
  $("#title").textContent = shot.title;
  $("#count").textContent = count(index + 1) + " / " + count(shots.length);
  $("#original").href = shot.source;
  $("#preview").hidden = !shot.preview;
  $("#note").textContent = shot.note;
  const key = { Cannon: 7, Rampart: 7, SouthBattery: 8 }[shot.key];
  const entry = $("#goto-cannon");
  entry.hidden = !views[key - 1]?.source;
  if (!entry.hidden) {
    entry.textContent =
      "步行时按 " + key + " 查看" + data.walk[key - 1].name + "位 →";
    entry.onclick = () => showWalk(key - 1);
  }
  mark("#photos button", index);
  route(shot);
  record(shot);
}
function showWalk(index) {
  walkIndex = index;
  const view = views[index];
  $("#walk-img").alt = view.title;
  $("#walk-img").src = view.source;
  $("#walk-name").textContent = view.title + " · 实体预览";
  $("#walk-original").href = view.source;
  mark("#walk-views button", index);
}
function move(step) {
  const items = walkTab() ? views : shots;
  if (!current()?.source) return;
  const available = items.filter((row) => row.source);
  const i = available.indexOf(current());
  const next = available[(i + step + available.length) % available.length];
  if (walkTab()) showWalk(items.indexOf(next));
  else showPhoto(items.indexOf(next));
  if (dialog.open) enlarge();
}
function tabs() {
  if (dialog.open) dialog.close();
  $("#walk").hidden = !walkTab();
  $("#gallery").hidden = walkTab();
  all("nav a").forEach((link) => {
    if (link.hash === (walkTab() ? "#walk" : "#gallery"))
      link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  window.scrollTo(0, 0);
}
function draw() {
  const width = canvas.clientWidth,
    height = canvas.clientHeight;
  if (full.naturalWidth) {
    const scale = Math.min(
      width / full.naturalWidth,
      height / full.naturalHeight,
    );
    shiftX = limit(
      shiftX,
      Math.max(0, (scale * full.naturalWidth * zoom - width) / 2),
    );
    shiftY = limit(
      shiftY,
      Math.max(0, (scale * full.naturalHeight * zoom - height) / 2),
    );
  }
  full.style.transform =
    "translate(" + shiftX + "px," + shiftY + "px) scale(" + zoom + ")";
  canvas.classList.toggle("zoomed", zoom > 1);
  $("#scale").textContent = Math.round(zoom * 100) + "% · 还原";
  $("#minus").disabled = zoom === 1;
  $("#plus").disabled = zoom === 5;
}
function magnify(amount, x = 0, y = 0) {
  const before = zoom;
  zoom = Math.max(1, Math.min(before * amount, 5));
  shiftX = x + ((shiftX - x) * zoom) / before;
  shiftY = y + ((shiftY - y) * zoom) / before;
  draw();
}
function reset() {
  zoom = 1;
  shiftX = 0;
  shiftY = 0;
  start = null;
  draw();
}
function enlarge() {
  const item = current();
  $("#view-name").textContent = item.title + (item.preview ? " · 小样" : "");
  full.src = item.source;
  full.alt = item.title;
  if (!dialog.open) dialog.showModal();
  const only =
    (walkTab() ? views : shots).filter((row) => row.source).length <= 1;
  all("dialog [data-step]").forEach((button) => (button.disabled = only));
  reset();
}
function bindZoom() {
  $("#open").onclick = $("#walk-open").onclick = enlarge;
  $("#plus").onclick = () => magnify(1.5);
  $("#minus").onclick = () => magnify(1 / 1.5);
  $("#scale").onclick = canvas.ondblclick = reset;
  $("#close").onclick = () => dialog.close();
  full.onload = draw;
  window.addEventListener("resize", () => {
    if (dialog.open) draw();
  });
  canvas.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      const box = canvas.getBoundingClientRect();
      magnify(
        event.deltaY < 0 ? 1.2 : 1 / 1.2,
        event.clientX - box.left - box.width / 2,
        event.clientY - box.top - box.height / 2,
      );
    },
    { passive: false },
  );
  canvas.onpointerdown = (event) => {
    if (!event.isPrimary) return;
    canvas.setPointerCapture(event.pointerId);
    start = { x: event.clientX - shiftX, y: event.clientY - shiftY };
  };
  canvas.onpointermove = (event) => {
    if (!event.isPrimary || !start || zoom === 1) return;
    shiftX = event.clientX - start.x;
    shiftY = event.clientY - start.y;
    draw();
  };
  canvas.onpointerup = (event) => {
    if (!event.isPrimary) return;
    if (zoom === 1 && start) {
      const box = canvas.getBoundingClientRect();
      magnify(
        2,
        event.clientX - box.left - box.width / 2,
        event.clientY - box.top - box.height / 2,
      );
    }
    start = null;
  };
  canvas.onlostpointercapture = () => {
    start = null;
  };
}
function bindKeys() {
  all("[data-step]").forEach(
    (button) => (button.onclick = () => move(Number(button.dataset.step))),
  );
  all(".caption [data-step]").forEach(
    (button) => (button.disabled = shots.length < 2),
  );
  document.addEventListener("keydown", (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      move(e.key === "ArrowLeft" ? -1 : 1);
    } else if (
      walkTab() &&
      /^[1-9]$/.test(e.key) &&
      views[Number(e.key) - 1]?.source
    ) {
      showWalk(Number(e.key) - 1);
      if (dialog.open) enlarge();
    }
  });
  all("[data-zone]").forEach((button) => {
    const indices = shots
      .map((item, i) => (item.zone === button.dataset.zone ? i : -1))
      .filter((i) => i >= 0);
    button.disabled = !indices.length;
    if (!indices.length) return;
    button.title =
      indices.length > 1
        ? "点击切换这里的 " + indices.length + " 个机位"
        : "查看" + shots[indices[0]].title;
    button.onclick = () => {
      showPhoto(indices[(indices.indexOf(photoIndex) + 1) % indices.length]);
      ensureVisible();
    };
  });
}
function bindPlan() {
  const street = $("#detail");
  const buttons = all(".route [data-zone]");
  if (buttons.some((button) => !button.disabled)) {
    street.onclick = (e) => {
      const y = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        street.getScreenCTM().inverse(),
      ).y;
      const offset =
        (y - street.viewBox.baseVal.y) / street.viewBox.baseVal.height;
      buttons[offset < 0.25 ? 0 : offset > 0.75 ? 2 : 1].click();
    };
    street.classList.add("selectable");
  }
  const city = $('[data-zone="city"]');
  if (!city.disabled) {
    $("#overview").onclick = () => city.click();
    $("#overview").classList.add("selectable");
  }
}
function setup() {
  all("[data-cannon]").forEach(
    (element) =>
      (element.hidden = !views[Number(element.dataset.cannon) - 1]?.source),
  );
  $("#return-guide").hidden = !views.some((row, i) => i >= 6 && row.source);
  $("#dimensions").textContent =
    "墙高 " + data.height + " 米　·　主街宽 " + data.width + " 米";
  $("#walk-distance").textContent = data.length
    ? "可步行约 " + Math.round(data.length) + " 米"
    : "";
  data.files.forEach((file) => {
    const blend = file.path.endsWith(".blend");
    const link = add($("#files"), "a", file.name + (blend ? " ↓" : " ↗"));
    link.href = file.path;
    link.title = file.path;
    if (blend) link.download = file.path;
    else {
      link.target = "_blank";
      link.rel = "noopener";
    }
  });
  configurePicture($("#open"), $("#main"));
  configurePicture($("#walk-open"), $("#walk-img"));
  shots.forEach((shot, i) => thumb(shot, i, false));
  views.forEach((view, i) => thumb(view, i, true));
  $("#empty").hidden = shots.length > 0;
  $("#images").hidden = !shots.length;
  if (shots.length) showPhoto(0);
  else {
    all(".pin").forEach((pin) => (pin.style.display = "none"));
    $(".key").hidden = true;
  }
  $("#walk-figure").hidden = !views[walkIndex].source;
  if (views[walkIndex].source) showWalk(walkIndex);
  bindZoom();
  bindKeys();
  bindPlan();
  window.addEventListener("hashchange", tabs);
  tabs();
}
setup();
