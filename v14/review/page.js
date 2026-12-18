"use strict";

const byId = (id) => document.getElementById(id);
const query = (selector) => document.querySelector(selector);
const each = (selector, action) =>
  document.querySelectorAll(selector).forEach(action);
const DATA = JSON.parse(byId("data").textContent);
const TITLES = { compact: "紧凑", wide: "宽松" };
const USAGE = {
  residence: "住宅",
  shop_house: "商住楼",
  workshop: "作坊",
  warehouse: "仓库",
  guild_hall: "会馆",
};
const MEASURE_FORMAT = new Intl.NumberFormat("zh-CN", {
  maximumFractionDigits: 2,
});
const meters = (value) => MEASURE_FORMAT.format(value) + " 米";
const map = byId("viewport");
const initial = query(".atlas").viewBox.baseVal;
const FRAME = [
  initial.x + initial.width / 2,
  initial.y + initial.height / 2,
  initial.width,
  initial.height,
];
const MAX_ZOOM = 24;
const DETAIL_ZOOM = 7;
const DRAG_LIMIT = 4;
const STEP = 1.5;
const TARGET_MS = DATA.bridge.limit_ms;
const SLIDE_MS = 650;
const LABEL_SCALE = 6;
let mode = "compact";
let selected = null;
let centerX = FRAME[0];
let centerY = FRAME[1];
let zoom = 1;
let drag = null;
let carousel = null;

function showTab() {
  const name = location.hash.substring(1);
  const tab = ["map", "model", "bridge"].includes(name) ? name : "map";
  each("main>section", (section) => {
    section.hidden = section.id !== tab;
  });
  each("nav a", (link) => {
    if (link.hash === "#" + tab) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (tab === "map") updateCamera(centerX, centerY, zoom);
  if (tab !== "bridge") stopPlayback();
  window.scrollTo(0, 0);
}

function fillFacts(element, entries) {
  element.replaceChildren();
  for (const [label, value] of entries) {
    const key = document.createElement("dt");
    key.textContent = label;
    const fact = document.createElement("dd");
    fact.textContent = value;
    element.append(key, fact);
  }
}

function setChoice(attribute, choice) {
  each("[data-" + attribute + "]", (control) => {
    control.setAttribute(
      "aria-pressed",
      String(control.dataset[attribute] === choice),
    );
  });
}

function showGrid() {
  const active = byId("grid").checked;
  map.classList.toggle("grid", active);
  byId("plan-caption").hidden = active;
  byId("grid-caption").hidden = !active;
  const grid = DATA[mode].grid;
  byId("grid-size").textContent =
    grid.candidate +
    " 个候选格中，" +
    grid.land_cells +
    " 格有陆地，" +
    grid.occupied +
    " 格有建筑。" +
    grid.multi_cell +
    " 栋跨格，每栋只计一次。";
  byId("cells").href = mode + "/cells.json";
}

function showMode(next) {
  if (mode !== next) clearLot();
  mode = next;
  const otherMode = mode === "compact" ? "wide" : "compact";
  const records = DATA[mode];
  const count = records.count;
  const delta = count - DATA[otherMode].count;
  setChoice("mode", mode);
  each(".drawing", (drawing) => {
    drawing.hidden = drawing.dataset.plan !== mode;
  });
  byId("mode-title").textContent = TITLES[mode] + "方案";
  byId("total").textContent = count;
  byId("difference").textContent = delta
    ? "比" +
      TITLES[otherMode] +
      "方案" +
      (delta > 0 ? "多" : "少") +
      Math.abs(delta) +
      " 栋。"
    : "两种方案栋数相同。";
  fillFacts(byId("totals"), [
    ["原有 / 新增", records.core + " / " + (count - records.core) + " 栋"],
    ["临街面合计", meters(records.frontage)],
    ["新增平均面宽", meters(records.width)],
    ["新增平均进深", meters(records.depth)],
    ["地块含后院", (records.area / 10000).toFixed(2) + " 公顷"],
  ]);
  byId("print").href = "review/" + mode + ".svg";
  byId("plan").href = mode + "/plan.json";
  showGrid();
  updateCamera(centerX, centerY, zoom);
}

function updateCamera(x, y, next) {
  zoom = Math.max(1, Math.min(MAX_ZOOM, next));
  const clamp = (position, middle, extent) =>
    middle + Math.max(-extent, Math.min(extent, position - middle));
  centerX = clamp(x, FRAME[0], (FRAME[2] / 2) * (1 - 1 / zoom));
  centerY = clamp(y, FRAME[1], (FRAME[3] / 2) * (1 - 1 / zoom));
  const width = FRAME[2] / zoom;
  const height = FRAME[3] / zoom;
  const frame = [centerX - width / 2, centerY - height / 2, width, height].join(
    " ",
  );
  each(".atlas", (image) => image.setAttribute("viewBox", frame));
  const scale = Math.min(map.clientWidth / width, map.clientHeight / height);
  map.classList.toggle("detail", scale >= LABEL_SCALE);
  const target = Math.min(130, map.clientWidth * 0.2);
  const length =
    [100, 50, 20, 10, 5, 2, 1].find((n) => n * scale <= target) || 1;
  byId("meter").style.width = scale * length + "px";
  byId("distance").textContent = length + " m";
  byId("tip").hidden = true;
}

function resetView() {
  clearLot();
  updateCamera(FRAME[0], FRAME[1], 1);
}

function clearLot() {
  query(".road-focus")?.remove();
  if (selected) selected.classList.remove("selected");
  selected = null;
  byId("summary").hidden = false;
  byId("selection").hidden = true;
  byId("building").value = "";
  byId("notice").className = "";
  byId("notice").textContent = "可直接点选地图中的建筑或后院。";
}

function selectLot(code) {
  const item = DATA[mode].lots[code];
  if (!item) {
    byId("notice").className = "error";
    byId("notice").textContent = "查不到该楼号。请检查编号及当前方案。";
    return;
  }
  clearLot();
  byId("building").value = code;
  selected = query('.drawing:not([hidden]) [data-lot="' + code + '"]');
  selected.classList.add("selected");
  byId("summary").hidden = true;
  byId("selection").hidden = false;
  byId("address").textContent = code;
  byId("usage").textContent = [
    item.core ? "原有" : "新增",
    USAGE[item.archetype] || item.archetype,
    item.floors + " 层",
  ].join(" · ");
  fillFacts(byId("details"), [
    ["地块编号", item.lot_id],
    ["街道编号", item.road_id],
    ["所属主格", item.owner],
    ["面宽", meters(item.frontage_m)],
    [
      "进深 / 后院",
      MEASURE_FORMAT.format(item.depth_m) +
        " / " +
        meters(item.depth_m - item.body_depth_m),
    ],
    ["屋脊高度", meters(item.ridge_m)],
  ]);
  const box = selected.getBBox();
  updateCamera(
    box.x + box.width / 2,
    box.y + box.height / 2,
    Math.max(DETAIL_ZOOM, zoom),
  );
}

function wheelZoom(event) {
  event.preventDefault();
  const transform = query(".drawing:not([hidden]) .atlas").getScreenCTM();
  const anchor = new DOMPoint(event.clientX, event.clientY).matrixTransform(
    transform.inverse(),
  );
  const next = Math.min(
    MAX_ZOOM,
    Math.max(1, zoom * (event.deltaY > 0 ? 0.8 : 1.25)),
  );
  const offset = 1 - zoom / next;
  updateCamera(
    centerX + (anchor.x - centerX) * offset,
    centerY + (anchor.y - centerY) * offset,
    next,
  );
}

function dragStart(event) {
  if (event.target.closest("button") || event.button !== 0 || !event.isPrimary)
    return;
  const lot = event.target.closest("[data-lot]");
  drag = {
    x: event.clientX,
    y: event.clientY,
    cx: centerX,
    cy: centerY,
    lot: lot?.dataset.lot,
    moved: false,
  };
  map.setPointerCapture(event.pointerId);
}

function trackCursor(event) {
  if (drag) {
    const dx = drag.x - event.clientX;
    const dy = drag.y - event.clientY;
    if (Math.hypot(dx, dy) > DRAG_LIMIT) drag.moved = true;
    if (!drag.moved) return;
    const scale =
      Math.min(map.clientWidth / FRAME[2], map.clientHeight / FRAME[3]) * zoom;
    updateCamera(drag.cx + dx / scale, drag.cy + dy / scale, zoom);
    return;
  }
  const lot = event.target.closest("[data-lot]");
  const tip = byId("tip");
  tip.hidden = !lot || event.pointerType === "touch";
  if (tip.hidden) return;
  const bounds = map.getBoundingClientRect();
  tip.textContent = lot.dataset.lot;
  if (byId("grid").checked)
    tip.textContent += " · " + DATA[mode].lots[lot.dataset.lot].owner;
  tip.style.left =
    Math.min(
      event.clientX - bounds.x + 13,
      bounds.width - tip.offsetWidth - 6,
    ) + "px";
  tip.style.top =
    Math.max(0, event.clientY - bounds.y - tip.offsetHeight - 7) + "px";
}

function moveCamera(event) {
  if (event.target !== map) return;
  const pan = 35 / zoom;
  const offsets = {
    ArrowLeft: [-pan, 0],
    ArrowRight: [pan, 0],
    ArrowUp: [0, -pan],
    ArrowDown: [0, pan],
  };
  if (Object.hasOwn(offsets, event.key)) {
    event.preventDefault();
    const [x, y] = offsets[event.key];
    updateCamera(centerX + x, centerY + y, zoom);
  } else if (event.key === "+" || event.key === "=") byId("plus").click();
  else if (event.key === "-") byId("minus").click();
  else if (event.key === "Escape" || event.key === "Home") resetView();
}

function installMap() {
  each("[data-mode]", (el) => (el.onclick = () => showMode(el.dataset.mode)));
  byId("plus").onclick = () => updateCamera(centerX, centerY, zoom * STEP);
  byId("minus").onclick = () => updateCamera(centerX, centerY, zoom / STEP);
  byId("reset").onclick = resetView;
  byId("back").onclick = resetView;
  byId("finder").onsubmit = (event) => {
    event.preventDefault();
    const text = byId("building").value.trim().toUpperCase();
    const code = /^H?(\d{1,4})$/.exec(text);
    selectLot(code ? "H" + code[1].padStart(3, "0") : "");
  };
  byId("grid").onchange = showGrid;
  map.addEventListener("wheel", wheelZoom, { passive: false });
  map.addEventListener("pointerdown", dragStart);
  map.addEventListener("pointermove", trackCursor);
  map.addEventListener("pointerleave", () => {
    byId("tip").hidden = true;
  });
  map.addEventListener("pointercancel", () => {
    drag = null;
  });
  map.addEventListener("pointerup", (event) => {
    if (!event.isPrimary) return;
    if (drag && !drag.moved && drag.lot) selectLot(drag.lot);
    drag = null;
  });
  map.addEventListener("keydown", moveCamera);
  new ResizeObserver(() => updateCamera(centerX, centerY, zoom)).observe(map);
  showMode("compact");
}

function addRow(body, values, target = false) {
  const row = body.insertRow();
  for (const value of values) {
    const cell = row.insertCell();
    cell.textContent = typeof value === "number" ? value.toFixed(2) : value;
    if (target && typeof value === "number" && value > TARGET_MS)
      cell.className = "over";
  }
  return row;
}

function focusSegment(segment) {
  byId("segments").close();
  clearLot();
  const [[x1, y1], [x2, y2]] = segment.ends;
  const trace = document.createElementNS("http://www.w3.org/2000/svg", "path");
  trace.setAttribute("class", "road-focus");
  trace.setAttribute("d", "M" + x1 + " " + -y1 + " L" + x2 + " " + -y2);
  query(".drawing:not([hidden]) .atlas").append(trace);
  const size = Math.max(
    Math.abs(x1 - x2) / FRAME[2],
    Math.abs(y1 - y2) / FRAME[3],
  );
  updateCamera(
    (x1 + x2) / 2,
    -(y1 + y2) / 2,
    Math.min(DETAIL_ZOOM, 0.75 / size),
  );
  byId("summary").hidden = true;
  byId("selection").hidden = false;
  byId("address").textContent = "第 " + (segment.segment_index + 1) + " 段";
  byId("usage").textContent = segment.road_id;
  fillFacts(byId("details"), [
    ["道路中线", meters(segment.length_m)],
    ["可建街面", meters(segment.buildable_m)],
    ["已用街面", meters(segment.built_m)],
    ["栋数", String(segment.lot_count)],
    ["限制因素", segment.reasons.join("、") || "—"],
  ]);
  map.scrollIntoView({ block: "nearest" });
}

function showSegments() {
  const body = byId("segments-body");
  body.replaceChildren();
  byId("segment-title").textContent = TITLES[mode] + "方案 · 各街段用地";
  for (const segment of DATA[mode].segments) {
    const row = addRow(body, [
      "",
      String(segment.segment_index + 1),
      segment.length_m,
      segment.buildable_m,
      segment.built_m,
      String(segment.lot_count),
      segment.reasons.join("、") || "—",
    ]);
    const button = document.createElement("button");
    button.textContent = segment.road_id;
    button.onclick = () => focusSegment(segment);
    row.cells[0].append(button);
  }
  byId("segments").showModal();
}

function showShot(shot) {
  setChoice("shot", shot);
  for (const key of Object.keys(TITLES)) {
    const url = key + "/" + shot + ".png";
    byId(key).src = url;
    byId("full-" + key).href = url;
  }
}

function setSplit(value) {
  const fraction = Number(value) / Number(byId("split").max);
  byId("split").value = value;
  byId("comparison").style.setProperty("--position", 100 * fraction + "%");
  query("#comparison .left-tag").hidden = fraction < 0.25;
  query("#comparison .right-tag").hidden = fraction > 0.75;
  byId("handle").hidden = fraction === 0 || fraction === 1;
  setChoice("split", String(value));
}

function showFrame(number) {
  const { frames } = DATA.bridge.walk;
  const last = frames.length - 1;
  const index = Math.max(0, Math.min(last, number));
  const frame = frames[index];
  byId("prev").disabled = index === 0;
  byId("next").disabled = index === last;
  byId("frame").value = index;
  byId("frame-number").value = index + 1 + " / " + frames.length;
  byId("heading").textContent =
    (frame.direction === "east" ? "向东" : "向西") +
    " · X " +
    meters(frame.x_m);
  byId("still").src = "bridge/" + frame.file;
  byId("frame-link").href = byId("still").src;
  if (index === last) stopPlayback();
}

function stopPlayback() {
  clearInterval(carousel);
  carousel = null;
  byId("play").textContent = "播放";
}

function playOrPause() {
  if (carousel !== null) {
    stopPlayback();
    return;
  }
  const slider = byId("frame");
  if (slider.value === slider.max) showFrame(0);
  byId("play").textContent = "暂停";
  carousel = setInterval(() => showFrame(slider.valueAsNumber + 1), SLIDE_MS);
}

function showDirect(runs) {
  for (const run of runs) {
    addRow(
      query("#launch tbody"),
      [
        run.samples + " 次",
        run.initial_ms.toFixed(2),
        run.first_ms,
        run.warm_ms,
      ],
      true,
    );
  }
  const latest = runs.at(-1);
  const outcome = (value) => (value > TARGET_MS ? "超过" : "未超过");
  byId("direct-note").textContent =
    "直达时 " +
    latest.samples +
    " 采样首轮" +
    outcome(latest.first_ms) +
    TARGET_MS +
    " 毫秒。静置后测得 " +
    latest.warm_ms.toFixed(2) +
    " 毫秒。";
}

function describeTest({ baseline, optimized, restored_groups, walk }) {
  const range = (runs, key) => {
    const values = runs.map((run) => run[key]);
    return (
      Math.min(...values).toFixed(1) + "–" + Math.max(...values).toFixed(1)
    );
  };
  const slowest = Array.from(
    new Set(optimized.map((run) => run.worst_view)),
  ).join(" / ");
  const worstMixed = Math.max(
    ...Object.values(walk.mixed).map((run) => run.max_crossing_ms),
  );
  byId("method").textContent =
    "以上为实体模式首次步行的数据。计入重复通过和快速折返后，全部中档时跨格最长 " +
    walk.max_crossing_ms.toFixed(2) +
    " 毫秒，混合精度时最长 " +
    worstMixed.toFixed(2) +
    " 毫秒。上图取自材质预览。";
  byId("cold").textContent =
    "按顺序先测主街时，三次独立启动的 G2 首次绘制由 " +
    range(baseline, "initial_ms") +
    " 毫秒变为 " +
    range(optimized, "initial_ms") +
    " 毫秒。调整后首轮最慢机位 " +
    slowest +
    " 仍需 " +
    range(optimized, "worst_ms") +
    " 毫秒。";
  byId("restored").textContent =
    "复测发现 " +
    restored_groups +
    " 个集合内的陈设顺序发生变化。按原顺序恢复后，画面校验一致。";
}

function installBridge() {
  const { baseline, optimized, ablation, walk } = DATA.bridge;
  showDirect(DATA.bridge.direct_runs);
  describeTest(DATA.bridge);
  baseline.forEach((run, i) => {
    addRow(
      query("#timings tbody"),
      [
        "第 " + (i + 1) + " 次",
        run.first_ms,
        run.repeat_ms,
        optimized[i].first_ms,
        optimized[i].repeat_ms,
      ],
      true,
    );
  });
  for (const [key, name] of Object.entries({
    water: "水面",
    glass: "玻璃",
    props: "陈设",
  })) {
    const { control_ms, test_ms } = ablation[key];
    const delta = test_ms - control_ms;
    addRow(query("#ablation tbody"), [
      name,
      control_ms,
      test_ms,
      (delta > 0 ? "+" : "") + delta.toFixed(2),
    ]);
  }
  byId("route").textContent =
    "试段 " +
    meters(walk.distance_m) +
    " · " +
    walk.fps.toFixed(1) +
    " 帧/秒 · 跨格最长 " +
    walk.standard.cold.max_crossing_ms.toFixed(2) +
    " 毫秒";
  const slider = byId("frame");
  slider.max = walk.frames.length - 1;
  byId("play").onclick = playOrPause;
  slider.onpointerdown = stopPlayback;
  byId("next").onpointerdown = stopPlayback;
  byId("prev").onpointerdown = stopPlayback;
  slider.oninput = () => showFrame(slider.valueAsNumber);
  byId("next").onclick = () => showFrame(slider.valueAsNumber + 1);
  byId("prev").onclick = () => showFrame(slider.valueAsNumber - 1);
  showFrame(0);
}

each("[data-shot]", (el) => (el.onclick = () => showShot(el.dataset.shot)));
each("[data-split]", (el) => (el.onclick = () => setSplit(el.dataset.split)));
byId("split").oninput = (event) => setSplit(event.target.value);
byId("open-segments").onclick = showSegments;
byId("close").onclick = () => byId("segments").close();
window.addEventListener("hashchange", showTab);
installMap();
showTab();
showShot("overview");
installBridge();
