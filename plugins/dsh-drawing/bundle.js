(() => {
  // model.mjs
  var TYPES = /* @__PURE__ */ new Set(["circle", "rect", "line", "path", "text"]);
  var LIMIT = 1e4;
  function createDocument() {
    return { width: 1200, height: 800, objects: [], version: 0 };
  }
  function validateDocument(doc) {
    if (!doc || !Number.isInteger(doc.width) || !Number.isInteger(doc.height) || doc.width < 100 || doc.height < 100 || doc.width > 1e4 || doc.height > 1e4 || !Array.isArray(doc.objects) || doc.objects.length > LIMIT) throw Error("\u753B\u5E03\u6570\u636E\u65E0\u6548");
    const ids = /* @__PURE__ */ new Set();
    for (const o of doc.objects) {
      if (!o || typeof o.id !== "string" || ids.has(o.id) || !TYPES.has(o.type)) throw Error("\u5BF9\u8C61\u6807\u8BC6\u6216\u7C7B\u578B\u65E0\u6548");
      if (o.transform !== void 0) throw Error("\u8BF7\u7528 tx \u548C ty \u8868\u793A\u4F4D\u79FB");
      ids.add(o.id);
      if (!/^[\w-]{1,100}$/.test(o.id)) throw Error("\u5BF9\u8C61\u6807\u8BC6\u65E0\u6548");
      if (![o.stroke, o.fill].every((v) => typeof v === "string" && /^(none|#[a-f0-9]{3}|#[a-f0-9]{6})$/i.test(v))) throw Error("\u989C\u8272\u65E0\u6548");
      const required = { circle: ["x", "y", "r"], rect: ["x", "y", "width", "height"], line: ["x", "y", "x2", "y2"], path: [], text: ["x", "y"] }[o.type];
      if (required.some((k) => !Number.isFinite(o[k]))) throw Error("\u5BF9\u8C61\u5750\u6807\u6216\u5C3A\u5BF8\u65E0\u6548");
      if (["r", "width", "height", "rx", "fontSize"].some((k) => o[k] !== void 0 && (!Number.isFinite(o[k]) || o[k] < 0 || o[k] > 1e4))) throw Error("\u5BF9\u8C61\u5C3A\u5BF8\u65E0\u6548");
      for (const k of ["x", "y", "width", "height", "r", "x2", "y2", "tx", "ty"]) if (o[k] !== void 0 && (!Number.isFinite(o[k]) || Math.abs(o[k]) > 1e6)) throw Error("\u5BF9\u8C61\u5750\u6807\u65E0\u6548");
      if (typeof o.stroke !== "string" || typeof o.fill !== "string" || !Number.isFinite(o.strokeWidth) || o.strokeWidth < 0 || o.strokeWidth > 100) throw Error("\u5BF9\u8C61\u6837\u5F0F\u65E0\u6548");
      if (o.type === "path" && (typeof o.d !== "string" || o.d.length > 5e4 || !/^\s*[Mm]\s*[+\-.\d]/.test(o.d) || /[\v\f]/.test(o.d) || !/^[MmLlHhVvCcSsQqTtAaZz0-9eE+.,\s-]+$/.test(o.d))) throw Error("\u81EA\u7531\u7EBF\u6761\u65E0\u6548");
      if (o.type === "text" && (typeof o.text !== "string" || o.text.length > 1e4 || /[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]/u.test(o.text))) throw Error("\u6587\u5B57\u5BF9\u8C61\u65E0\u6548");
    }
    return doc;
  }
  var esc = (s) => String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  function toSVG(doc) {
    validateDocument(doc);
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + doc.width + " " + doc.height + '" width="' + doc.width + '" height="' + doc.height + '">' + doc.objects.map((o) => {
      const a = 'transform="translate(' + (o.tx ?? 0) + " " + (o.ty ?? 0) + ')" fill="' + esc(o.fill) + '" stroke="' + esc(o.stroke) + '" stroke-width="' + o.strokeWidth + '" stroke-linecap="round" stroke-linejoin="round"';
      if (o.type === "circle") return '<circle id="' + esc(o.id) + '" cx="' + o.x + '" cy="' + o.y + '" r="' + o.r + '" ' + a + "/>";
      if (o.type === "rect") return '<rect id="' + esc(o.id) + '" x="' + o.x + '" y="' + o.y + '" width="' + o.width + '" height="' + o.height + '" rx="' + (o.rx ?? 0) + '" ' + a + "/>";
      if (o.type === "line") return '<line id="' + esc(o.id) + '" x1="' + o.x + '" y1="' + o.y + '" x2="' + o.x2 + '" y2="' + o.y2 + '" ' + a + "/>";
      if (o.type === "path") return '<path id="' + esc(o.id) + '" d="' + esc(o.d) + '" ' + a + "/>";
      return '<text id="' + esc(o.id) + '" x="' + o.x + '" y="' + o.y + '" font-size="' + (o.fontSize ?? 28) + '" font-family="sans-serif" ' + a + ">" + esc(o.text) + "</text>";
    }).join("") + "</svg>";
  }
  var numeric = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;
  function number(value) {
    if (!numeric.test(value.trim()) || !Number.isFinite(Number(value))) throw Error("SVG \u6570\u503C\u65E0\u6548");
    return Number(value);
  }
  function numbers(value) {
    return value.trim().split(/\s*,\s*|\s+/).map(number);
  }
  function offset(value) {
    if (value === void 0) return [0, 0];
    const match = /^translate\s*\(([^()]*)\)$/.exec(value.trim());
    if (!match) throw Error("\u4EC5\u652F\u6301 translate \u4F4D\u79FB");
    const parts = numbers(match[1]);
    if (parts.length > 2) throw Error("SVG \u4F4D\u79FB\u65E0\u6548");
    return [parts[0], parts[1] ?? 0];
  }
  var attrs = { svg: "xmlns width height viewBox", circle: "cx cy r", rect: "x y width height rx", line: "x1 y1 x2 y2", path: "d", text: "x y font-size font-family" };
  function parseAttrs(type, source) {
    const allowed = attrs[type].split(" ");
    if (type !== "svg") allowed.push("id", "transform", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin");
    const out = /* @__PURE__ */ Object.create(null), re = /\s+([\w-]+)\s*=\s*(?:"([^"<>]*)"|'([^'<>]*)')/y;
    let at = 0;
    while (at < source.length) {
      re.lastIndex = at;
      const m = re.exec(source);
      if (!m) {
        if (!source.slice(at).trim()) break;
        throw Error("SVG \u5C5E\u6027\u683C\u5F0F\u9519\u8BEF");
      }
      if (!allowed.includes(m[1]) || m[1] in out) throw Error("SVG \u5C5E\u6027\u91CD\u590D\u6216\u4E0D\u53D7\u652F\u6301");
      const value = m[2] ?? m[3];
      if (/url\s*\(|&/i.test(value)) throw Error("SVG \u5C5E\u6027\u503C\u65E0\u6548");
      out[m[1]] = value;
      at = re.lastIndex;
    }
    return out;
  }
  function decodeText(value) {
    const entities = { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" };
    if (/&(?!lt;|gt;|amp;|quot;|apos;)/.test(value)) throw Error("SVG \u6587\u5B57\u5B9E\u4F53\u65E0\u6548");
    return value.replace(/&(lt|gt|amp|quot|apos);/g, (_, key) => entities[key]);
  }
  function fromSVG(xml) {
    if (typeof xml !== "string" || xml.length > 5 * 1024 * 1024) throw Error("SVG \u4E0D\u53D7\u652F\u6301\u6216\u8FC7\u5927");
    const root = /^\s*<svg\b([^<>]*)>([\s\S]*)<\/svg\s*>\s*$/.exec(xml);
    if (!root) throw Error("\u4E0D\u662F\u652F\u6301\u7684 SVG \u6587\u4EF6");
    const a = parseAttrs("svg", root[1]), doc = createDocument();
    if (a.xmlns !== void 0 && a.xmlns !== "http://www.w3.org/2000/svg") throw Error("SVG \u547D\u540D\u7A7A\u95F4\u65E0\u6548");
    const vb = a.viewBox === void 0 ? null : numbers(a.viewBox);
    doc.width = a.width === void 0 ? vb?.[2] ?? doc.width : number(a.width);
    doc.height = a.height === void 0 ? vb?.[3] ?? doc.height : number(a.height);
    if (vb && (vb.length !== 4 || vb[0] !== 0 || vb[1] !== 0 || vb[2] !== doc.width || vb[3] !== doc.height)) throw Error("\u4E0D\u652F\u6301\u6B64 SVG \u89C6\u53E3");
    const body = root[2], tag = /\s*<(circle|rect|line|path|text)\b([^<>]*?)(?:\/>|>([^<]*)<\/\1\s*>)/y;
    let at = 0;
    while (at < body.length) {
      tag.lastIndex = at;
      const m = tag.exec(body);
      if (!m) {
        if (!body.slice(at).trim()) break;
        throw Error("SVG \u5305\u542B\u4E0D\u53D7\u652F\u6301\u7684\u5185\u5BB9");
      }
      at = tag.lastIndex;
      const type = m[1], v = parseAttrs(type, m[2]), n = (key, fallback = "0") => number(v[key] ?? fallback);
      if (type !== "text" && m[3]?.trim()) throw Error("\u56FE\u5F62\u5185\u5BB9\u65E0\u6548");
      const [tx, ty] = offset(v.transform);
      const o = { type, tx, ty, id: v.id ?? "import-" + (doc.objects.length + 1), stroke: v.stroke ?? "#222222", fill: v.fill ?? (type === "text" ? "#222222" : "none"), strokeWidth: n("stroke-width", "3") };
      if (type === "circle") Object.assign(o, { x: n("cx"), y: n("cy"), r: n("r") });
      if (type === "rect") Object.assign(o, { x: n("x"), y: n("y"), width: n("width"), height: n("height"), rx: n("rx") });
      if (type === "line") Object.assign(o, { x: n("x1"), y: n("y1"), x2: n("x2"), y2: n("y2") });
      if (type === "path") o.d = v.d;
      if (type === "text") Object.assign(o, { x: n("x"), y: n("y"), text: decodeText(m[3] ?? ""), fontSize: n("font-size", "28") });
      doc.objects.push(o);
      if (doc.objects.length > LIMIT) throw Error("\u5BF9\u8C61\u8FC7\u591A");
    }
    return validateDocument(doc);
  }

  // state.mjs
  var token = () => crypto.randomUUID();
  async function deliverDrawingJob(call, id, execute) {
    const owner = { id, token: token() };
    if (!(await call("claim", owner)).claimed) return;
    let result;
    try {
      result = await execute();
    } catch (e) {
      result = { error: e.message };
    }
    await call("ack", { ...owner, result });
  }
  var filename = (path) => path.split(/[\\/]/).pop();
  var maxRecent = 12;
  var maxThumbnail = 24 * 1024;
  function defaultName() {
    const now = /* @__PURE__ */ new Date(), pad = (n) => String(n).padStart(2, "0");
    return "\u6211\u7684\u753B\u4F5C-" + now.getFullYear() + pad(now.getMonth() + 1) + pad(now.getDate()) + "-" + token().slice(0, 6) + ".svg";
  }
  function thumbnail(doc) {
    if (doc.objects.length > 120 || doc.objects.reduce((n, o) => n + (o.d?.length || 0) + (o.text?.length || 0), 0) > maxThumbnail) return "";
    const svg = toSVG(doc);
    return new TextEncoder().encode(svg).length <= maxThumbnail ? svg : "";
  }
  function recentWorks(items) {
    const recent = [];
    for (const item of Array.isArray(items) ? items : []) {
      const path = typeof item === "string" ? item : item?.path;
      if (typeof path !== "string" || !path || path.length > 4096 || recent.some((r) => r.path === path)) continue;
      let svg = "";
      if (typeof item.thumbnail === "string" && item.thumbnail.length <= maxThumbnail && item.thumbnail) {
        try {
          svg = thumbnail(fromSVG(item.thumbnail));
        } catch {
        }
      }
      recent.push({ path, name: filename(path), thumbnail: svg });
      if (recent.length === maxRecent) break;
    }
    return recent;
  }
  var groupedId = /^dshg-([a-f0-9]{32})-[a-f0-9]{32}$/;
  var compactId = () => token().replaceAll("-", "");
  function restoreGroups(document2) {
    validateDocument(document2);
    return { ...document2, objects: document2.objects.map((o) => {
      const match = groupedId.exec(o.id);
      return match ? { ...o, groupId: match[1] } : o;
    }) };
  }
  function makeObject({ groupId: ignored, ...props }, groupId) {
    const base = { stroke: "#222222", fill: "none", strokeWidth: 4, ...props };
    return groupId ? { ...base, groupId, id: "dshg-" + groupId + "-" + compactId() } : { ...base, id: token() };
  }
  function checkFields(values, type, creating) {
    const fields = { circle: ["x", "y", "r"], rect: ["x", "y", "width", "height", "rx"], line: ["x", "y", "x2", "y2"], path: ["d"], text: ["x", "y", "text", "fontSize"] };
    if (!Object.hasOwn(fields, type)) throw Error("\u56FE\u5F62\u7C7B\u578B\u65E0\u6548");
    const allowed = [...fields[type], "stroke", "fill", "strokeWidth", "tx", "ty"];
    if (creating) allowed.push("type");
    for (const key of Object.keys(values)) if (!allowed.includes(key)) throw Error("\u4E0D\u652F\u6301\u5C5E\u6027 " + key);
  }
  function patch(o, { id, groupId, ...changes }) {
    return { ...o, ...changes };
  }
  function createDrawingModel(sid) {
    let doc = createDocument(), history = [doc], cursor = 0, io = Promise.resolve(), timer, generation = token(), restored = false;
    let s = {
      path: "",
      displayName: defaultName(),
      fileVersion: "",
      revision: 0,
      visible: false,
      dirty: false,
      tool: "pen",
      size: 6,
      status: "",
      zoom: 1,
      color: "#2463eb",
      selected: [],
      recent: [],
      canUndo: false,
      canRedo: false,
      aiStatus: "",
      aiNotice: "",
      changedIds: []
    };
    const listeners = /* @__PURE__ */ new Set();
    function set(values) {
      s = { ...s, ...values, canUndo: cursor > 0, canRedo: cursor + 1 < history.length };
      listeners.forEach((f) => f());
    }
    function sub(f) {
      listeners.add(f);
      return () => listeners.delete(f);
    }
    let storageKey;
    try {
      const key = "dsh-drawing-tab-owner", owner = sessionStorage.getItem(key) || token();
      sessionStorage.setItem(key, owner);
      storageKey = "dsh-drawing:" + [location.pathname, sid, owner].map(encodeURIComponent).join(":");
      const saved = JSON.parse(localStorage.getItem(storageKey) || "null");
      if (saved) {
        const path = saved.path || "", displayName = filename(path) || saved.displayName || s.displayName;
        doc = restoreGroups(saved.document);
        history = [doc];
        restored = !!saved.dirty;
        set({
          path,
          input: path,
          displayName,
          fileVersion: saved.fileVersion ?? "",
          dirty: restored,
          revision: Math.max(doc.version || 0, saved.revision || 0),
          recent: recentWorks(saved.recent),
          status: restored ? "\u5DF2\u6062\u590D\u672C\u5730\u8349\u7A3F\uFF0C\u8BF7\u6838\u5BF9\u540E\u624B\u52A8\u4FDD\u5B58" : "\u5DF2\u6062\u590D\u4E0A\u6B21\u753B\u5E03"
        });
      }
    } catch {
      set({ storageError: "\u672C\u5730\u8349\u7A3F\u8BFB\u53D6\u5931\u8D25\uFF0C\u5F53\u524D\u753B\u5E03\u4ECD\u53EF\u4F7F\u7528" });
    }
    function stash() {
      if (!storageKey) return;
      try {
        const { path, displayName, fileVersion, dirty, recent, revision } = s;
        localStorage.setItem(storageKey, JSON.stringify({ document: doc, path, displayName, fileVersion, dirty, recent, revision, generation }));
        if (s.storageError) set({ storageError: "" });
      } catch {
        set({ storageError: "\u672C\u5730\u8349\u7A3F\u4FDD\u5B58\u5931\u8D25\uFF0C\u4FEE\u6539\u4ECD\u4FDD\u7559\u5728\u5F53\u524D\u9875\u9762\uFF0C\u8BF7\u4FDD\u5B58\u5230\u5DE5\u4F5C\u533A" });
      }
    }
    function remember(path, snapshot2) {
      const item = { path, name: filename(path), thumbnail: thumbnail(snapshot2) };
      set({ recent: [item, ...s.recent.filter((r) => r.path !== path)].slice(0, maxRecent) });
      stash();
    }
    function autosave() {
      clearTimeout(timer);
      if (restored || !s.dirty) return;
      timer = setTimeout(() => {
        if (s.dirty) void save(void 0, false).catch(() => {
        });
      }, 700);
    }
    async function call(action, data = {}) {
      const r = await fetch("/dsh-drawing", { method: "POST", headers: { "Content-Type": "application/json", "X-DSH-Drawing": "1" }, body: JSON.stringify({ sessionId: sid, action, ...data }) });
      if (!r.ok) throw Error("\u7ED8\u753B\u8FDE\u63A5\u5931\u8D25");
      const v = await r.json();
      if (v.error) throw Error(v.error);
      return v;
    }
    function change(next, selected = []) {
      doc = { ...next, version: s.revision + 1 };
      set({ dirty: true, revision: doc.version, status: "\u672A\u4FDD\u5B58", selected, changedIds: [] });
      stash();
      autosave();
    }
    function commit(next, selected = []) {
      validateDocument(next);
      history = history.slice(0, cursor + 1);
      history.push(next);
      if (history.length > 51) history.shift();
      cursor = history.length - 1;
      change(next, selected);
    }
    function undo() {
      if (s.canUndo) change(history[--cursor]);
    }
    function redo() {
      if (s.canRedo) change(history[++cursor]);
    }
    function selectionIds(id, individual = false) {
      const target = doc.objects.find((o) => o.id === id);
      if (!target) return [];
      if (individual || !target.groupId) return [id];
      return doc.objects.filter((o) => o.groupId === target.groupId).map((o) => o.id);
    }
    function select(ids) {
      const known = new Set(doc.objects.map((o) => o.id));
      set({ selected: [...new Set(ids)].filter((id) => known.has(id)) });
    }
    function transformSelection(changes, revision = s.revision) {
      if (revision !== s.revision) throw Error("\u753B\u5E03\u5DF2\u53D8\u5316\uFF0C\u8BF7\u91CD\u65B0\u9009\u62E9");
      const ids = new Set(s.selected);
      if (!ids.size) return false;
      const objects = doc.objects.map((o) => {
        if (!ids.has(o.id)) return o;
        const delta = typeof changes === "function" ? changes({ ...o }) : changes;
        const { dx, dy, ...props } = delta;
        if (dx !== void 0) props.tx = (o.tx ?? 0) + dx;
        if (dy !== void 0) props.ty = (o.ty ?? 0) + dy;
        return patch(o, props);
      });
      commit({ ...doc, objects }, s.selected);
      return true;
    }
    function serial(work) {
      const next = io.then(work, work);
      io = next.catch(() => {
      });
      return next;
    }
    async function save(path, manual = true, expectedRevision, active = () => true) {
      path = path?.trim() || s.path || s.displayName;
      clearTimeout(timer);
      const requestGeneration = generation, requestPath = s.path;
      return serial(async () => {
        if (!active() || generation !== requestGeneration || requestPath !== s.path) throw Error("\u4F5C\u54C1\u6216\u89C6\u56FE\u5DF2\u5207\u6362\uFF0C\u4FDD\u5B58\u5DF2\u53D6\u6D88");
        if (expectedRevision !== void 0 && s.revision !== expectedRevision) throw Error("\u753B\u5E03\u5DF2\u53D8\u5316\uFF0C\u4FDD\u5B58\u5DF2\u53D6\u6D88");
        const snapshot2 = doc, version = path === s.path ? s.fileVersion : "";
        set({ busy: true, status: "\u6B63\u5728\u4FDD\u5B58\u2026" });
        try {
          const out = await call("save", { path, document: snapshot2, version });
          set({
            path,
            input: path,
            displayName: filename(path),
            fileVersion: out.version,
            dirty: snapshot2 !== doc,
            status: snapshot2 === doc ? "\u5DF2\u4FDD\u5B58\u5230\u5DE5\u4F5C\u533A" : "\u6709\u65B0\u4FEE\u6539\u672A\u4FDD\u5B58"
          });
          if (manual) restored = false;
          remember(path, snapshot2);
          await view().catch(() => {
          });
          autosave();
          return out;
        } catch (e) {
          set({ status: (manual ? "\u4FDD\u5B58\u5931\u8D25\uFF1A" : "\u81EA\u52A8\u4FDD\u5B58\u5931\u8D25\uFF1A") + e.message });
          stash();
          throw e;
        } finally {
          set({ busy: false });
        }
      });
    }
    async function rename(name) {
      try {
        const stem = name?.trim().replace(/\.svg$/i, "").trim();
        if (!stem || /[\\/:*?"<>|\x00-\x1f]|[. ]$/.test(stem)) throw Error("\u8BF7\u8F93\u5165\u6709\u6548\u7684\u4F5C\u54C1\u540D\u79F0\uFF0C\u4E0D\u8981\u5305\u542B\u8DEF\u5F84");
        const path = s.path.slice(0, s.path.length - filename(s.path).length) + stem + ".svg";
        if (path === s.path) return false;
        const old = s.path;
        const out = await save(path);
        if (old && !s.dirty) set({ status: "\u5DF2\u53E6\u5B58\u4E3A " + s.displayName + "\uFF0C\u539F\u6587\u4EF6\u5DF2\u4FDD\u7559" });
        return out;
      } catch (e) {
        set({ status: "\u6539\u540D\u5931\u8D25\uFF1A" + e.message });
        throw e;
      }
    }
    function reset(next, path = "", fileVersion = "") {
      clearTimeout(timer);
      doc = { ...next, version: s.revision + 1 };
      history = [doc];
      cursor = 0;
      generation = token();
      restored = false;
      set({
        path,
        input: path,
        displayName: filename(path) || defaultName(),
        fileVersion,
        revision: doc.version,
        dirty: false,
        selected: [],
        preview: null,
        erasePreview: null,
        changedIds: [],
        aiStatus: "",
        aiNotice: "",
        status: path ? "\u5DF2\u6253\u5F00\u5DE5\u4F5C\u533A\u4F5C\u54C1" : "\u5DF2\u65B0\u5EFA\u753B\u5E03"
      });
      if (path) remember(path, doc);
      else stash();
    }
    async function newDocument() {
      if (s.busy) {
        set({ status: "\u8BF7\u7B49\u5F85\u6587\u4EF6\u64CD\u4F5C\u5B8C\u6210\u540E\u518D\u65B0\u5EFA" });
        return false;
      }
      const before = doc;
      if (s.dirty && !await (api.confirmDiscard || globalThis.confirm)("\u5F53\u524D\u4FEE\u6539\u5C1A\u672A\u4FDD\u5B58\uFF0C\u786E\u5B9A\u653E\u5F03\u4FEE\u6539\u5E76\u65B0\u5EFA\u753B\u5E03\u5417\uFF1F")) return false;
      if (doc !== before) {
        set({ status: "\u4F5C\u54C1\u5DF2\u53D8\u5316\uFF0C\u8BF7\u91CD\u65B0\u64CD\u4F5C" });
        return false;
      }
      reset(createDocument());
      void view().catch(() => {
      });
      return true;
    }
    async function open(path, active = () => true) {
      path = path?.trim();
      if (!path) throw Error("\u8BF7\u8F93\u5165\u5DE5\u4F5C\u533A\u4E2D\u7684 SVG \u6587\u4EF6\u8DEF\u5F84");
      const requestGeneration = generation, before = doc, requestPath = s.path;
      return serial(async () => {
        const current = () => active() && doc === before && generation === requestGeneration && requestPath === s.path;
        if (!current()) throw Error("\u4F5C\u54C1\u5DF2\u5207\u6362\uFF0C\u8BF7\u91CD\u65B0\u6253\u5F00");
        if (s.dirty && !await (api.confirmDiscard || globalThis.confirm)("\u5F53\u524D\u4FEE\u6539\u5C1A\u672A\u4FDD\u5B58\uFF0C\u4ECD\u8981\u6253\u5F00\u5176\u4ED6\u4F5C\u54C1\u5417\uFF1F")) return false;
        if (!current()) throw Error("\u4F5C\u54C1\u5DF2\u53D8\u5316\uFF0C\u8BF7\u91CD\u65B0\u6253\u5F00");
        clearTimeout(timer);
        set({ busy: true, status: "\u6B63\u5728\u6253\u5F00\u2026", preview: null });
        try {
          const v = await call("load", { path });
          if (!current()) throw Error("\u64CD\u4F5C\u671F\u95F4\u4F1A\u8BDD\u3001\u753B\u5E03\u6216\u89C6\u56FE\u5DF2\u66F4\u6539\uFF0C\u8BF7\u91CD\u65B0\u6253\u5F00");
          reset(restoreGroups(v.document), path, v.version);
          const opened = generation;
          await view().catch(() => {
          });
          return active() && generation === opened;
        } catch (e) {
          set({ status: "\u6253\u5F00\u5931\u8D25\uFF1A" + e.message });
          throw e;
        } finally {
          set({ busy: false });
          autosave();
        }
      });
    }
    function visibility(visible) {
      if (s.visible !== visible) {
        generation = token();
        set({ visible });
        stash();
        void view().catch(() => {
        });
      }
    }
    function snapshot() {
      return { generation, revision: s.revision, visible: s.visible, target: s.path || s.displayName };
    }
    async function view() {
      await call("view", { path: s.path, version: s.fileVersion, ...snapshot() });
    }
    function edit(a) {
      const objects = [...doc.objects], index = objects.findIndex((o) => o.id === a.id), old = objects[index];
      if (a.action !== "draw" && !old) throw Object.assign(Error("\u627E\u4E0D\u5230\u76EE\u6807\u56FE\u5F62"), { code: "TARGET_NOT_FOUND" });
      let changedIds = [a.id], object;
      switch (a.action) {
        case "duplicate":
          object = makeObject(old);
          objects.push(object);
          changedIds = [object.id];
          break;
        case "draw":
        case "replace": {
          if (!Array.isArray(a.objects) || !a.objects.length) throw Error("\u7F3A\u5C11\u56FE\u5F62");
          const group = old ? a.objects.length > 1 ? compactId() : old.groupId : void 0;
          const parts = a.objects.map((o, i) => {
            try {
              checkFields(o, o?.type, true);
              const part = makeObject(o, group);
              validateDocument({ ...doc, objects: [part] });
              return part;
            } catch (e) {
              throw Object.assign(Error("\u7B2C " + (i + 1) + " \u4E2A\u56FE\u5F62\uFF1A" + e.message), { code: "INVALID_OBJECT" });
            }
          });
          if (old) objects.splice(index, 1, ...parts);
          else objects.push(...parts);
          changedIds = parts.map((o) => o.id);
          break;
        }
        case "update":
          checkFields(a.changes, old.type, false);
          objects[index] = patch(old, a.changes);
          break;
        case "remove":
          objects.splice(index, 1);
          break;
        case "reorder":
          if (!Number.isInteger(a.to) || a.to < 0 || a.to >= objects.length) throw Error("\u56FE\u5C42\u4F4D\u7F6E\u65E0\u6548");
          objects.splice(index, 1);
          objects.splice(a.to, 0, old);
          break;
        default:
          throw Error("\u672A\u77E5\u7ED8\u753B\u64CD\u4F5C");
      }
      commit({ ...doc, objects });
      return { changedIds };
    }
    async function execute(a, ctx, active) {
      if (!active() || ctx.target !== void 0 && ctx.target !== (s.path || s.displayName) || ctx.path !== void 0 && ctx.path !== s.path || ctx.visible !== void 0 && ctx.visible !== s.visible || ctx.generation !== void 0 && ctx.generation !== generation || ctx.revision !== void 0 && ctx.revision !== s.revision)
        throw Object.assign(Error("\u753B\u5E03\u6216\u89C6\u56FE\u5DF2\u53D8\u5316\uFF0C\u672C\u6B21\u64CD\u4F5C\u5DF2\u505C\u6B62"), { code: "CANVAS_CHANGED" });
      if (a.action === "open") {
        if (!await open(a.path, active)) throw Error("\u6253\u5F00\u5DF2\u53D6\u6D88");
        visibility(true);
        return { path: s.path };
      }
      if (a.action === "state" || a.action === "read") {
        if (a.action === "state") visibility(true);
        return { path: s.path, displayName: s.displayName, visible: s.visible, dirty: s.dirty, selected: s.selected, document: doc };
      }
      if (a.action === "save" || a.action === "close") {
        const before = generation, revision = s.revision;
        if (a.action === "save" || s.dirty) await save(a.action === "save" ? a.path : s.path, true, revision, active);
        if (!active() || before !== generation || s.revision !== revision || s.dirty) throw Error("\u753B\u5E03\u5DF2\u53D8\u5316\u6216\u5C1A\u672A\u4FDD\u5B58\uFF0C\u8BF7\u91CD\u65B0\u786E\u8BA4");
        if (a.action === "save") return { path: s.path };
        visibility(false);
        const closed = generation;
        await view();
        if (!active() || closed !== generation || s.revision !== revision) throw Error("\u753B\u5E03\u5DF2\u53D8\u5316\uFF0C\u8BF7\u91CD\u65B0\u786E\u8BA4");
        return { visible: false };
      }
      if (a.action === "undo" || a.action === "redo") {
        if (a.action === "undo" ? !s.canUndo : !s.canRedo) throw Error("\u6CA1\u6709\u53EF\u64A4\u9500\u6216\u91CD\u505A\u7684\u64CD\u4F5C");
        const previous = doc.objects;
        if (a.action === "undo") undo();
        else redo();
        const changedIds = doc.objects.filter((o, i) => o !== previous[i]).map((o) => o.id);
        return { document: doc, changedIds };
      }
      const result = edit(a);
      if (a.action === "draw") visibility(true);
      return result;
    }
    async function run(job, active = () => true) {
      if (s.aiStatus === "busy") return { error: "\u753B\u5E03\u6B63\u5728\u5904\u7406\u53E6\u4E00\u9879\u64CD\u4F5C" };
      set({ aiStatus: "busy", aiNotice: "AI \u6B63\u5728\u5904\u7406\u753B\u5E03\u64CD\u4F5C", changedIds: [] });
      try {
        if (!["state", "read"].includes(job.args.action) && (!job.turn?.generation || !Number.isSafeInteger(job.turn.revision))) throw Error("\u7F3A\u5C11\u753B\u5E03\u72B6\u6001");
        const data = await execute(job.args, job.turn ?? {}, active);
        const changedIds = data.changedIds ?? [];
        set({ aiStatus: "done", aiNotice: changedIds.length ? "AI \u5DF2\u5904\u7406 " + changedIds.length + " \u4E2A\u5BF9\u8C61" : "AI \u64CD\u4F5C\u5DF2\u5B8C\u6210", changedIds });
        return { success: true, snapshot: snapshot(), ...data };
      } catch (e) {
        set({ aiStatus: "error", aiNotice: e.message, changedIds: [] });
        return { error: e.message, code: e.code };
      }
    }
    const api = {
      get doc() {
        return doc;
      },
      get s() {
        return s;
      },
      set,
      sub,
      call,
      commit,
      undo,
      redo,
      save,
      rename,
      newDocument,
      open,
      view,
      snapshot,
      run,
      visibility,
      selectionIds,
      select,
      transformSelection
    };
    return api;
  }

  // ui.mjs
  function createDrawingUI(React, model, show, insertInstruction) {
    const { createElement: h, useEffect, useRef, useState, useSyncExternalStore } = React;
    const uid = () => crypto.randomUUID();
    const icons = { select: "M4 3l13 8-6 1-3 6z", pen: "M4 15L14 5l3 3L7 18H3v-4M12 7l3 3", erase: "M3 12l8-9 7 7-8 9H8zM7 8l7 7", shape: "M4 4h12v12H4z", text: "M3 4h14M10 4v14M7 18h6", undo: "M7 5L3 9l4 4M3 9h8a6 6 0 010 12", redo: "M13 5l4 4-4 4M17 9H9a6 6 0 000 12", pan: "M7 10V5a1 1 0 012 0v5-7a1 1 0 012 0v7-6a1 1 0 012 0v6-3a1 1 0 012 0v7l-3 5H8l-5-7a1 1 0 012-1z", file: "M4 3h8l4 4v11H4zM12 3v5h4", fit: "M3 8V3h5M12 3h5v5M17 12v5h-5M8 17H3v-5" };
    const icon = (name) => h("svg", { width: 16, height: 16, viewBox: "0 0 20 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true }, h("path", { d: icons[name] || icons.shape }));
    const css = ".dsh-drawing{display:flex;flex-direction:column;height:100%;min-width:0;position:relative;color:var(--dsw-alias-label-primary,currentColor);font-size:13px;line-height:1.4;--dd-focus:var(--dsw-alias-link,#2563eb);container-type:inline-size;overflow:hidden}.dsh-drawing *{box-sizing:border-box}.dsh-drawing button,.dsh-drawing input{font:inherit;color:inherit}.dsh-drawing button{height:32px;border:1px solid color-mix(in srgb,currentColor 20%,transparent);border-radius:7px;background:transparent;padding:0 8px;cursor:pointer}.dsh-drawing button:hover{background:color-mix(in srgb,currentColor 10%,transparent)}.dsh-drawing button:focus-visible,.dsh-drawing input:focus-visible{outline:2px solid var(--dsw-alias-link,#2563eb);outline-offset:2px}.dsh-drawing button[aria-pressed=true]{background:color-mix(in srgb,var(--dsw-alias-link,#2563eb) 16%,transparent)}.dd-toolbar,.dd-properties{display:flex;align-items:center;gap:6px;padding:6px 8px;border-bottom:1px solid color-mix(in srgb,currentColor 16%,transparent);flex-wrap:wrap}.dd-group,.dd-file,.dd-colors,.dd-zoom{display:flex;align-items:center;gap:4px}.dd-file{margin-left:auto}.dd-toolbar button{width:32px;padding:0}.dd-toolbar .dd-file button{width:auto}.dd-properties{min-height:40px;overflow:auto}.dd-properties input[type=color]{width:28px;height:28px;padding:2px;border:1px solid currentColor;border-radius:6px}.dd-properties input[type=range]{width:100px;accent-color:var(--dsw-alias-link,#2563eb)}.dd-swatch{width:22px!important;height:22px!important;padding:0!important;border-radius:50%!important}.dd-workspace{position:relative;flex:1;min-height:120px;display:flex;align-items:center;justify-content:center;overflow:hidden;background:color-mix(in srgb,currentColor 5%,transparent);touch-action:none}.dd-workspace>svg{box-shadow:0 5px 18px #0002}.dd-empty{position:absolute;text-align:center;color:#475569;background:#fff;border-radius:8px;pointer-events:none}.dd-empty strong{display:block;color:inherit;font-size:16px;margin-bottom:4px}.dd-pop{position:absolute;z-index:5;right:8px;top:45px;min-width:180px;max-height:min(70vh,420px);overflow:auto;padding:5px;background:var(--dsw-alias-button-floating-fill,#fff);border:1px solid color-mix(in srgb,currentColor 25%,transparent);border-radius:9px;box-shadow:0 12px 30px #0004}.dd-pop button{display:flex;align-items:center;gap:8px;width:100%;text-align:left;border:0}.dd-pop hr{border:0;border-top:1px solid color-mix(in srgb,currentColor 18%,transparent)}.dd-muted{opacity:.65;padding:4px 8px}.dd-recent img{object-fit:contain;background:#fff}.dd-selection,.dd-notice{position:absolute;z-index:4;left:8px;bottom:38px;display:flex;align-items:center;gap:8px;padding:6px 8px;background:var(--dsw-alias-button-floating-fill,#fff);border:1px solid color-mix(in srgb,currentColor 25%,transparent);border-radius:8px;box-shadow:0 5px 18px #0002}.dd-notice{left:auto;right:8px}.dsh-drawing footer{display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:34px;padding:4px 8px;font-size:12px;opacity:.85}.dd-status{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dd-backdrop{position:absolute;inset:0;z-index:10;display:grid;place-items:center;background:#0003}.dd-dialog{width:min(360px,calc(100% - 24px));padding:16px;border-radius:10px;background:var(--dsw-alias-button-floating-fill,#fff);box-shadow:0 16px 40px #0005}.dd-dialog h2{font-size:15px;margin:0 0 12px}.dd-dialog input{width:100%;height:34px;padding:6px 8px;border:1px solid currentColor;border-radius:6px;background:transparent}.dd-dialog-actions{display:flex;justify-content:flex-end;gap:6px;margin-top:14px}.dd-pop{max-width:calc(100% - 16px)}.dd-recent span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dd-pop .dd-recent{height:46px}.dd-file button:first-child{padding:0 9px}.dd-file button:last-child{width:32px}.dd-properties label{display:flex;align-items:center;gap:6px}.dd-selection{max-width:calc(100% - 16px);flex-wrap:wrap}.dd-zoom{flex-shrink:0}.dd-zoom button{height:27px}.dd-empty{padding:12px}@container(max-width:420px){.dd-zoom button{padding:0 3px}.dd-properties{gap:4px}.dd-toolbar{gap:4px}.dd-toolbar button{width:29px}.dd-empty strong{font-size:14px}.dd-empty span{font-size:12px}.dd-pop{top:80px}.dd-selection{font-size:12px}}";
    const theme = `
.dsh-drawing button:not(.dd-swatch){font:inherit;border-radius:9px;cursor:pointer;color:inherit;border:0;background:transparent}
.dsh-drawing button:not(.dd-swatch):enabled:hover{background:var(--dsw-alias-interactive-bg-hover)}
.dsh-drawing button:disabled{cursor:default;opacity:.5}
.dsh-drawing :is(button,input):focus-visible{outline:2px solid var(--dsw-alias-label-secondary);outline-offset:-2px}
.dsh-drawing .dd-dialog input{box-sizing:border-box;border:1px solid var(--dsw-alias-border-l2);border-radius:10px;background:var(--dsw-alias-bg-layer-1);color:inherit;font:inherit;padding:8px 12px;width:100%;height:40px}
.dsh-drawing :is(.dd-file button:first-child,.dd-dialog-actions button:last-child):not(.dd-swatch){background:var(--dsw-alias-button-primary-fill);color:var(--dsw-alias-label-primary-inverted);padding:0 16px;min-height:36px;font-weight:500}

.dd-backdrop{background:var(--dsw-alias-bg-mask-1)}.dd-dialog label{display:block;font-weight:500}.dd-dialog input{margin-top:8px}.dd-dialog p{line-height:1.5;font-size:13px;overflow-wrap:anywhere}.dd-error{color:var(--dsw-alias-state-error-primary)}.dd-dialog input[aria-invalid=true]{border-color:var(--dsw-alias-state-error-primary)}.dsh-drawing{background:var(--dsw-alias-bg-base)}
.dsh-drawing button[aria-pressed=true]:not(.dd-swatch){background:var(--dsw-alias-interactive-bg-active);box-shadow:inset 0 0 0 1px var(--dsw-alias-border-l2)}
.dd-toolbar,.dd-properties{border-color:var(--dsw-alias-border-l1);padding:8px}
.dd-toolbar .dd-group+.dd-group{border-left:1px solid var(--dsw-alias-border-l1);padding-left:6px}
.dd-workspace{background:var(--dsw-alias-bg-layer-1)}
.dd-empty{color:#686868;font-size:14px;line-height:1.55;text-wrap:balance}
.dd-empty strong{font-size:20px;color:#202020;font-weight:600;margin:10px 0 6px}
.dd-empty svg{width:32px;height:32px}
.dd-pop,.dd-dialog,.dd-selection,.dd-notice{border:1px solid var(--dsw-alias-border-l1);border-radius:14px;box-shadow:var(--dsw-elevation-panel)}
.dsh-drawing footer{color:var(--dsw-alias-label-secondary);opacity:1;flex-wrap:wrap}
@container(max-width:420px){.dd-empty strong{font-size:16px}.dd-empty{font-size:12px}}
`;
    function Body({ sessionId, inputActions }) {
      const m = model(sessionId), s = useSyncExternalStore(m.sub, () => m.s), host = useRef(), root = useRef(), drag = useRef(), popup = useRef(), input = useRef(), returnTo = useRef(), individual = useRef(null);
      const [discard, setDiscard] = useState(null), [menu, setMenu] = useState(""), [dialog, setDialog] = useState(null), [view, setView] = useState({ scale: null, x: 0, y: 0 }), [colors, setColors] = useState(["#2463eb", "#111827", "#ef4444", "#f59e0b", "#16a34a"]), [flash, setFlash] = useState([]), [size, setSize] = useState({ w: 700, h: 500 });
      const doc = m.doc, fit = Math.max(0.01, Math.min((size.w - 24) / doc.width, (size.h - 24) / doc.height)), scale = view.scale ?? fit;
      const err = (e) => m.set({ status: e.message }), run = (fn) => {
        try {
          Promise.resolve(fn()).catch(err);
        } catch (e) {
          err(e);
        }
      };
      useEffect(() => {
        m.visibility(true);
      }, [m]);
      useEffect(() => {
        void m.view().catch(() => {
        });
      }, [sessionId, s.revision, s.visible]);
      useEffect(() => {
        const el = host.current;
        if (!el) return;
        const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
        ro.observe(el);
        return () => ro.disconnect();
      }, []);
      useEffect(() => {
        drag.current = null;
        setView({ scale: null, x: 0, y: 0 });
        individual.current = null;
      }, [sessionId, s.path]);
      useEffect(() => {
        if (!s.changedIds?.length) {
          setFlash([]);
          return;
        }
        setFlash(s.changedIds);
        const t = setTimeout(() => setFlash([]), 1600);
        return () => clearTimeout(t);
      }, [s.changedIds]);
      useEffect(() => {
        if (!menu && !dialog) return;
        popup.current?.querySelector("input,button")?.focus();
        const outside = (e) => {
          if (menu && !popup.current?.contains(e.target) && !returnTo.current?.contains(e.target)) setMenu("");
        };
        document.addEventListener("pointerdown", outside);
        return () => document.removeEventListener("pointerdown", outside);
      }, [menu, dialog]);
      useEffect(() => {
        m.confirmDiscard = (message) => new Promise((resolve) => setDiscard({ message, resolve }));
        return () => {
          delete m.confirmDiscard;
        };
      }, [m]);
      useEffect(() => () => discard?.resolve(false), [discard]);
      useEffect(() => {
        if (discard) popup.current?.querySelector("button")?.focus();
      }, [discard]);
      const resolveDiscard = (value) => {
        discard.resolve(value);
        setDiscard(null);
        requestAnimationFrame(() => input.current?.focus() || returnTo.current?.focus());
      };
      const close = () => {
        if (dialog?.busy) return;
        setMenu("");
        setDialog(null);
        requestAnimationFrame(() => returnTo.current?.focus());
      };
      function openMenu(name, e) {
        returnTo.current = e.currentTarget;
        setMenu(menu === name ? "" : name);
      }
      function ask(title, value, save) {
        setMenu("");
        setDialog({ title, value, save, revision: s.revision, path: s.path });
      }
      async function confirmDialog(e) {
        e.preventDefault();
        if (dialog.busy) return;
        const current = dialog, value = input.current.value.trim();
        const fail = (error) => setDialog((d) => d?.save === current.save ? { ...d, busy: false, error } : d);
        if (!value) {
          fail("\u8BF7\u8F93\u5165" + (dialog.title.includes("\u6587\u5B57") ? "\u6587\u5B57\u5185\u5BB9" : "\u4F5C\u54C1\u8DEF\u5F84\u6216\u540D\u79F0"));
          return;
        }
        if (dialog.path !== m.s.path || dialog.revision !== m.s.revision) {
          fail("\u4F5C\u54C1\u5DF2\u53D8\u5316\uFF0C\u8BF7\u53D6\u6D88\u540E\u91CD\u65B0\u64CD\u4F5C");
          return;
        }
        setDialog((d) => ({ ...d, busy: true, error: "" }));
        try {
          const result = await dialog.save(value);
          if (result === false) {
            fail(m.s.status || "\u672A\u5B8C\u6210\u64CD\u4F5C\uFF0C\u8BF7\u91CD\u8BD5");
            return;
          }
          setDialog((d) => {
            if (d?.save === current.save) {
              requestAnimationFrame(() => returnTo.current?.focus());
              return null;
            }
            return d;
          });
        } catch (e2) {
          fail(e2.message || "\u64CD\u4F5C\u5931\u8D25\uFF0C\u8BF7\u91CD\u8BD5");
        }
      }
      function key(e) {
        if (discard) {
          if (e.key === "Escape") {
            e.stopPropagation();
            resolveDiscard(false);
          }
          if (e.key === "Tab") {
            e.preventDefault();
            const list = [...popup.current.querySelectorAll("button")];
            list[(list.indexOf(document.activeElement) + 1) % list.length]?.focus();
          }
          return;
        }
        if (menu && ["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) {
          e.preventDefault();
          const items = [...popup.current.querySelectorAll("button:not(:disabled)")], i = items.indexOf(document.activeElement), n = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (i + (e.key === "ArrowUp" ? -1 : 1) + items.length) % items.length;
          items[n]?.focus();
          return;
        }
        if (e.key === "Escape") {
          e.stopPropagation();
          drag.current = null;
          m.set({ preview: null, erasePreview: null });
          close();
          return;
        }
        if (dialog && e.key === "Tab") {
          const list = [...popup.current.querySelectorAll("input:not(:disabled),button:not(:disabled)")], i = list.indexOf(document.activeElement);
          if (e.shiftKey && i === 0) {
            e.preventDefault();
            list.at(-1).focus();
          } else if (!e.shiftKey && i === list.length - 1) {
            e.preventDefault();
            list[0].focus();
          }
          return;
        }
        if (e.target.matches("input,textarea")) return;
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
          e.preventDefault();
          run(() => e.shiftKey ? m.redo() : m.undo());
        }
        if (e.code === "Space") {
          e.preventDefault();
          if (!e.repeat) m.set({ spacePan: true });
        }
      }
      function button(label, action, { glyph, active, disabled = false, ...extra } = {}) {
        return h("button", { type: "button", title: label, "aria-label": label, ...active !== void 0 ? { "aria-pressed": active } : {}, disabled, onClick: action, ...extra }, glyph ? icon(glyph) : label);
      }
      function tool(label, name, glyph) {
        return button(label, () => m.set({ tool: name }), { glyph, active: s.tool === name });
      }
      function point(e) {
        const q = new DOMPoint(e.clientX, e.clientY).matrixTransform(host.current.querySelector("[data-canvas]").getScreenCTM().inverse());
        return { x: q.x, y: q.y };
      }
      function cancel() {
        drag.current = null;
        m.set({ preview: null, erasePreview: null });
      }
      function start(e) {
        if (e.button !== 0 && e.button !== 1) return;
        if (drag.current) return;
        const p = point(e);
        if (s.spacePan || s.tool === "pan" || e.button === 1) {
          drag.current = { pan: true, client: { x: e.clientX, y: e.clientY }, view };
          e.currentTarget.setPointerCapture(e.pointerId);
          return;
        }
        const id = e.target.closest("[data-id]")?.dataset.id;
        let old = doc.objects.find((o) => o.id === id);
        if (!e.target.closest("[data-canvas]")) return;
        if (s.tool === "text") {
          returnTo.current = e.currentTarget;
          ask("\u6587\u5B57", "", (text) => m.commit({ ...m.doc, objects: [...m.doc.objects, { id: uid(), type: "text", x: p.x, y: p.y, text, fontSize: 28, stroke: "none", fill: s.color, strokeWidth: 0 }] }));
          return;
        }
        let ids = [];
        if (s.tool === "select" && !old) {
          const el = host.current.querySelector("[data-canvas]");
          const candidates = Array.from(el.querySelectorAll("[data-id]")).filter((x) => x.tagName.toLowerCase() === "path");
          const found = candidates.find((x) => {
            try {
              return x.isPointInStroke(new DOMPoint(e.clientX, e.clientY).matrixTransform(x.getScreenCTM().inverse()));
            } catch {
              return false;
            }
          });
          if (found) {
            const target = doc.objects.find((o) => o.id === found.dataset.id);
            if (target) {
              const group = m.selectionIds(target.id, individual.current === target.id);
              if (group.length) {
                m.select(group);
                old = target;
                ids = group;
              }
            }
          }
        }
        if (s.tool === "select" && !old) {
          m.select([]);
          individual.current = null;
          return;
        }
        if (s.tool === "select" && old) {
          ids = ids.length ? ids : m.selectionIds(old.id, individual.current === old.id);
          m.select(ids);
        }
        const d = { p, old, ids, id: uid(), pts: [p], revision: s.revision, path: s.path, tool: s.tool, objects: doc.objects };
        drag.current = d;
        e.currentTarget.setPointerCapture(e.pointerId);
        if (d.tool === "erase") eraseAt(d, p);
      }
      function move(e) {
        const d = drag.current;
        if (!d) return;
        if (d.pan) {
          setView({ ...d.view, x: d.view.x + e.clientX - d.client.x, y: d.view.y + e.clientY - d.client.y });
          return;
        }
        if (d.revision !== m.s.revision || d.path !== m.s.path) {
          cancel();
          err(Error("\u753B\u5E03\u5DF2\u66F4\u65B0\uFF0C\u8BF7\u91CD\u65B0\u64CD\u4F5C"));
          return;
        }
        const p = point(e);
        if (d.tool === "erase") {
          eraseAt(d, p);
          return;
        }
        const dx = p.x - d.p.x, dy = p.y - d.p.y;
        d.delta = { dx, dy };
        d.pts.push(p);
        if (d.tool === "select") {
          m.set({ preview: d.ids.map((id) => {
            const o2 = doc.objects.find((o3) => o3.id === id);
            return { ...o2, tx: (o2.tx ?? 0) + dx, ty: (o2.ty ?? 0) + dy };
          }) });
          return;
        }
        let o = { id: d.id, type: d.tool, x: d.p.x, y: d.p.y, stroke: s.color, fill: "none", strokeWidth: s.size };
        if (d.tool === "circle") o.r = Math.hypot(dx, dy) || 1;
        else if (d.tool === "rect") Object.assign(o, { x: Math.min(p.x, o.x), y: Math.min(p.y, o.y), width: Math.abs(dx) || 1, height: Math.abs(dy) || 1 });
        else if (d.tool === "line") Object.assign(o, { x2: p.x, y2: p.y });
        else if (d.tool === "arrow") {
          const a = Math.atan2(dy, dx), n = Math.max(12, s.size * 3), x = p.x, y = p.y;
          o = { ...o, type: "path", d: "M" + d.p.x + " " + d.p.y + " L" + x + " " + y + " M" + (x - n * Math.cos(a - 0.5)) + " " + (y - n * Math.sin(a - 0.5)) + " L" + x + " " + y + " L" + (x - n * Math.cos(a + 0.5)) + " " + (y - n * Math.sin(a + 0.5)) };
        } else o = { ...o, type: "path", d: d.pts.map((q, i) => (i ? "L" : "M") + q.x.toFixed(2) + " " + q.y.toFixed(2)).join(" ") };
        d.next = o;
        m.set({ preview: o });
      }
      function end(e) {
        const d = drag.current;
        if (!d) return;
        if (d.pan) {
          drag.current = null;
          return;
        }
        move(e);
        if (drag.current !== d) return;
        drag.current = null;
        m.set({ preview: null, erasePreview: null });
        if (d.revision !== m.s.revision || d.path !== m.s.path) return;
        run(() => {
          if (d.tool === "erase") {
            if (d.changed) m.commit({ ...doc, objects: d.objects });
            return;
          }
          if (d.tool === "select") {
            if (d.delta && Math.abs(d.delta.dx) + Math.abs(d.delta.dy) > 0.1) m.transformSelection(d.delta, d.revision);
            return;
          }
          if (d.next) m.commit({ ...doc, objects: [...doc.objects, d.next] });
        });
      }
      function eraseAt(d, p) {
        const from = d.last ?? p, radius = Math.max(8, s.size) / 2;
        d.last = p;
        const distance = (q) => {
          const dx = p.x - from.x, dy = p.y - from.y, t = Math.max(0, Math.min(1, ((q.x - from.x) * dx + (q.y - from.y) * dy) / (dx * dx + dy * dy || 1)));
          return Math.hypot(q.x - from.x - t * dx, q.y - from.y - t * dy);
        };
        d.objects = d.objects.flatMap((o) => {
          const tx = o.tx ?? 0, ty = o.ty ?? 0, limit = radius + o.strokeWidth / 2, near = (q) => distance({ x: q.x + tx, y: q.y + ty }) <= limit;
          if (o.type === "path" && /^\s*M\s*[-+\d.]/.test(o.d) && /^\s*M[-+0-9eE.,\s]+(?:L[-+0-9eE.,\s]+)*\s*$/.test(o.d)) {
            const values = o.d.match(/[-+]?(?:\d*\.)?\d+(?:e[-+]?\d+)?/gi)?.map(Number) ?? [], points = [];
            for (let i = 0; i + 1 < values.length; i += 2) points.push({ x: values[i], y: values[i + 1] });
            let hit2 = false, parts = [], part = [];
            const push = (q) => {
              if (!part.length || Math.hypot(q.x - part.at(-1).x, q.y - part.at(-1).y) > 1e-3) part.push(q);
            };
            for (let i = 0; i < points.length; i++) {
              const a = points[Math.max(0, i - 1)], b = points[i], count = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 2));
              for (let j = i ? 1 : 0; j <= count; j++) {
                const q = { x: a.x + (b.x - a.x) * j / count, y: a.y + (b.y - a.y) * j / count };
                if (near(q)) {
                  hit2 = true;
                  if (part.length > 1) parts.push(part);
                  part = [];
                } else push(q);
              }
            }
            if (part.length > 1) parts.push(part);
            if (!hit2) return [o];
            d.changed = true;
            return parts.map((pts, i) => ({ ...o, id: i ? uid() : o.id, d: pts.map((q, k) => (k ? "L" : "M") + q.x.toFixed(3) + " " + q.y.toFixed(3)).join(" ") }));
          }
          const el = Array.from(host.current.querySelectorAll("[data-id]")).find((el2) => el2.dataset.id === o.id);
          if (!el) return [o];
          let hit = false;
          if (typeof el.getTotalLength === "function") {
            const len = el.getTotalLength(), count = Math.max(1, Math.ceil(len / 3));
            for (let i = 0; i <= count && !hit; i++) hit = near(el.getPointAtLength(len * i / count));
          }
          if (!hit && o.fill !== "none" && typeof el.isPointInFill === "function") {
            const count = Math.max(1, Math.ceil(Math.hypot(p.x - from.x, p.y - from.y) / 3));
            for (let i = 0; i <= count && !hit; i++) hit = el.isPointInFill(new DOMPoint(from.x + (p.x - from.x) * i / count - tx, from.y + (p.y - from.y) * i / count - ty));
          }
          if (o.type === "text") {
            const b = el.getBBox(), count = Math.max(1, Math.ceil(Math.hypot(p.x - from.x, p.y - from.y) / 3));
            for (let i = 0; i <= count && !hit; i++) {
              const x = from.x + (p.x - from.x) * i / count - tx, y = from.y + (p.y - from.y) * i / count - ty;
              hit = x >= b.x - radius && x <= b.x + b.width + radius && y >= b.y - radius && y <= b.y + b.height + radius;
            }
          }
          if (hit) {
            d.changed = true;
            return [];
          }
          return [o];
        });
        m.set({ erasePreview: d.objects });
      }
      function object(o, preview = false) {
        const p = Array.isArray(s.preview) ? s.preview.find((p2) => p2.id === o.id) : s.preview?.id === o.id ? s.preview : null;
        if (!preview && p) o = p;
        const selected = s.selected.includes(o.id), hot = flash.includes(o.id);
        const common = { key: o.id, "data-id": o.id, transform: "translate(" + (o.tx ?? 0) + " " + (o.ty ?? 0) + ")", stroke: o.stroke, fill: o.fill, strokeWidth: o.strokeWidth, strokeLinecap: "round", strokeLinejoin: "round", style: { outline: selected ? "2px dashed var(--dd-focus)" : hot ? "3px solid var(--dd-focus)" : void 0, outlineOffset: 3 }, onDoubleClick: (e) => {
          e.stopPropagation();
          individual.current = o.id;
          m.select(m.selectionIds(o.id, true));
          if (o.type === "text") {
            returnTo.current = e.currentTarget;
            ask("\u7F16\u8F91\u6587\u5B57", o.text, (text) => m.transformSelection({ text }, s.revision));
          }
        } };
        return o.type === "circle" ? h("circle", { ...common, cx: o.x, cy: o.y, r: o.r }) : o.type === "rect" ? h("rect", { ...common, x: o.x, y: o.y, width: o.width, height: o.height, rx: o.rx }) : o.type === "line" ? h("line", { ...common, x1: o.x, y1: o.y, x2: o.x2, y2: o.y2 }) : o.type === "path" ? h("path", { ...common, d: o.d }) : h("text", { ...common, x: o.x, y: o.y, fontSize: o.fontSize ?? 28 }, o.text);
      }
      function color(value) {
        m.set({ color: value });
        setColors((c) => [value, ...c.filter((x) => x !== value)].slice(0, 6));
        if (s.selected.length) run(() => m.transformSelection((o) => o.type === "text" ? { fill: value } : { stroke: value }));
      }
      const menuAction = (label, fn) => button(label, () => {
        setMenu("");
        run(fn);
      }, { role: "menuitem" });
      const field = (title, value, save) => () => ask(title, value, save);
      const fileMenu = h("div", { ref: popup, className: "dd-pop", role: "menu", "aria-label": "\u6587\u4EF6\u83DC\u5355" }, menuAction("\u65B0\u5EFA\u4F5C\u54C1", () => m.newDocument()), menuAction("\u6253\u5F00\u4F5C\u54C1", field("\u6253\u5F00\u4F5C\u54C1", s.input ?? "", (v) => m.open(v))), menuAction("\u4FDD\u5B58\u4F5C\u54C1", () => m.save()), menuAction("\u53E6\u5B58\u4E3A", field("\u53E6\u5B58\u4E3A", s.path || s.displayName, (v) => m.save(v))), menuAction("\u91CD\u547D\u540D\u4F5C\u54C1", field("\u91CD\u547D\u540D\u4F5C\u54C1", s.displayName, (v) => m.rename(v))), menuAction("\u5BFC\u51FA SVG", () => download(toSVG(doc), filename2(s.displayName, "svg"))), menuAction("\u5BFC\u51FA PNG", () => downloadPNG(doc, filename2(s.displayName, "png"), m.set)), h("hr"), h("div", { className: "dd-muted" }, "\u6700\u8FD1\u4F5C\u54C1"), ...(s.recent ?? []).map((item) => {
        const r = typeof item === "string" ? { path: item, name: item } : item;
        return h("button", { key: r.path, type: "button", className: "dd-recent", role: "menuitem", title: r.path, onClick: () => {
          close();
          run(() => m.open(r.path));
        } }, r.thumbnail ? h("img", { src: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(r.thumbnail), alt: "", width: 56, height: 38 }) : h("span", { "aria-hidden": true }, "\u25A7"), h("span", null, r.name || r.path));
      }), !(s.recent ?? []).length && h("p", { className: "dd-muted" }, "\u6682\u65E0\u6700\u8FD1\u4F5C\u54C1"));
      const shapeMenu = h("div", { ref: popup, className: "dd-pop dd-shapes", role: "menu", "aria-label": "\u5F62\u72B6\u83DC\u5355" }, ...[["\u77E9\u5F62", "rect"], ["\u5706\u5F62", "circle"], ["\u76F4\u7EBF", "line"], ["\u7BAD\u5934", "arrow"]].map(([label, t]) => button(label, () => {
        m.set({ tool: t });
        close();
      }, { active: s.tool === t, role: "menuitem" })));
      const status = s.storageError || s.error || (s.aiStatus === "busy" || s.aiStatus === "error" ? s.aiNotice || s.notice || "\u5904\u7406\u4E2D\u2026" : s.status || s.notice || "\u81EA\u52A8\u4FDD\u5B58");
      const zoom = (f) => setView((v) => ({ ...v, scale: Math.max(0.05, Math.min(8, scale * f)) }));
      return h(
        "section",
        { ref: root, className: "dsh-drawing", "aria-label": "\u7ED8\u753B\u5DE5\u4F5C\u533A", "aria-busy": !!s.busy, onKeyDown: key, onKeyUp: (e) => {
          if (e.code === "Space") m.set({ spacePan: false });
        } },
        h("style", null, css + theme),
        h(
          "header",
          { className: "dd-toolbar" },
          h("div", { className: "dd-group", role: "group", "aria-label": "\u5386\u53F2" }, button("\u64A4\u9500", () => m.undo(), { glyph: "undo", disabled: !s.canUndo }), button("\u91CD\u505A", () => m.redo(), { glyph: "redo", disabled: !s.canRedo })),
          h("div", { className: "dd-group", role: "group", "aria-label": "\u7ED8\u753B\u5DE5\u5177" }, tool("\u9009\u62E9", "select", "select"), tool("\u753B\u7B14", "pen", "pen"), tool("\u6A61\u76AE\u64E6", "erase", "erase"), button("\u5F62\u72B6", (e) => openMenu("shape", e), { glyph: "shape", active: ["rect", "circle", "line", "arrow"].includes(s.tool), "aria-haspopup": "menu", "aria-expanded": menu === "shape" }), tool("\u6587\u5B57", "text", "text"), tool("\u5E73\u79FB", "pan", "pan")),
          h("div", { className: "dd-file" }, button("\u4FDD\u5B58\u4F5C\u54C1", () => run(() => m.save()), { disabled: !!s.busy }), button("\u6587\u4EF6\u64CD\u4F5C", (e) => openMenu("file", e), { glyph: "file", "aria-haspopup": "menu", "aria-expanded": menu === "file" }))
        ),
        h("div", { className: "dd-properties" }, h("input", { type: "color", value: s.color, "aria-label": "\u989C\u8272", onChange: (e) => color(e.target.value) }), h("div", { className: "dd-colors", "aria-label": "\u6700\u8FD1\u989C\u8272" }, ...colors.map((c) => h("button", { key: c, type: "button", title: c, "aria-label": "\u989C\u8272 " + c, "aria-pressed": s.color === c, className: "dd-swatch", style: { background: c }, onClick: () => color(c) }))), h("label", null, "\u7C97\u7EC6", h("input", { type: "range", min: 1, max: 40, value: s.size, "aria-label": "\u7B14\u753B\u7C97\u7EC6", onChange: (e) => m.set({ size: Number(e.target.value) }) })), h("svg", { width: 42, height: 28, "aria-label": s.size + " px \u7B14\u753B\u9884\u89C8" }, h("line", { x1: 8, x2: 34, y1: 14, y2: 14, stroke: s.color, strokeWidth: s.size, strokeLinecap: "round" }))),
        h("main", { ref: host, className: "dd-workspace", onPointerDown: start, onPointerMove: move, onPointerUp: end, onPointerCancel: cancel, onLostPointerCapture: cancel, onWheel: (e) => {
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            zoom(e.deltaY < 0 ? 1.1 : 1 / 1.1);
          } else setView((v) => ({ ...v, x: v.x - e.deltaX, y: v.y - e.deltaY }));
        } }, h("svg", { "data-canvas": true, role: "img", "aria-label": "\u7ED8\u753B\u753B\u5E03", tabIndex: 0, xmlns: "http://www.w3.org/2000/svg", viewBox: "0 0 " + doc.width + " " + doc.height, width: doc.width * scale, height: doc.height * scale, style: { flexShrink: 0, background: "#fff", transform: "translate(" + view.x + "px," + view.y + "px)", touchAction: "none", cursor: s.tool === "pan" || s.spacePan ? "grab" : s.tool === "select" ? "default" : "crosshair" } }, ...(s.erasePreview ?? doc.objects).map((o) => object(o)), s.preview && !Array.isArray(s.preview) && s.tool !== "select" && object(s.preview, true)), !doc.objects.length && !s.preview && h("div", { className: "dd-empty" }, icon("pen"), h("strong", null, "\u5F00\u59CB\u7ED8\u753B"), h("span", null, "\u76F4\u63A5\u7ED8\u753B\uFF0C\u6216\u544A\u8BC9 AI \u4F60\u60F3\u753B\u4EC0\u4E48\u3002"))),
        s.selected.length > 0 && h("div", { className: "dd-selection" }, h("span", null, "\u5DF2\u9009 " + s.selected.length + " \u4E2A\u5BF9\u8C61"), button("\u8BA9AI\u4FEE\u6539", () => run(() => insertInstruction("\u8BF7\u4FEE\u6539\u7ED8\u753B\u753B\u5E03\u4E2D\u5F53\u524D\u9009\u4E2D\u7684\u5BF9\u8C61\uFF0C\u5177\u4F53\u8981\u6C42\u662F\uFF1A", inputActions))), button("\u5220\u9664\u9009\u4E2D\u5BF9\u8C61", () => run(() => {
          m.commit({ ...doc, objects: doc.objects.filter((o) => !s.selected.includes(o.id)) });
        }))),
        flash.length > 0 && h("div", { className: "dd-notice", role: "status" }, s.aiNotice || s.notice || "AI \u5DF2\u66F4\u65B0\u753B\u5E03", button("\u64A4\u9500\u6B64\u6B21\u4FEE\u6539", () => {
          if (m.s.revision === s.revision) m.undo();
          setFlash([]);
        }, { disabled: !s.canUndo })),
        h("footer", null, h("span", { role: "status", className: "dd-status", title: status }, status), h("div", { className: "dd-zoom" }, button("\u7F29\u5C0F", () => zoom(1 / 1.2)), button("\u6062\u590D 100%", () => setView({ scale: 1, x: 0, y: 0 }), {}), h("span", null, Math.round(scale * 100) + "%"), button("\u653E\u5927", () => zoom(1.2)), button("\u9002\u5E94\u7A97\u53E3", () => setView({ scale: null, x: 0, y: 0 }), { glyph: "fit" }))),
        menu === "file" && fileMenu,
        menu === "shape" && shapeMenu,
        discard && h("div", { className: "dd-backdrop" }, h("div", { ref: popup, className: "dd-dialog", role: "alertdialog", "aria-modal": true, "aria-label": "\u653E\u5F03\u672A\u4FDD\u5B58\u7684\u4FEE\u6539" }, h("h2", null, "\u653E\u5F03\u672A\u4FDD\u5B58\u7684\u4FEE\u6539\uFF1F"), h("p", null, "\u672A\u4FDD\u5B58\u7684\u4FEE\u6539\u5C06\u4E22\u5931\u3002"), h("div", { className: "dd-dialog-actions" }, button("\u4FDD\u7559\u4FEE\u6539", () => resolveDiscard(false)), button("\u653E\u5F03\u4FEE\u6539", () => resolveDiscard(true))))),
        dialog && !discard && h("div", { className: "dd-backdrop", onPointerDown: (e) => {
          if (e.target === e.currentTarget) close();
        } }, h("form", { ref: popup, className: "dd-dialog", role: "dialog", "aria-modal": true, "aria-label": dialog.title, onSubmit: confirmDialog }, h("h2", null, dialog.title), h("label", null, dialog.title.includes("\u6587\u5B57") ? "\u6587\u5B57\u5185\u5BB9" : dialog.title === "\u91CD\u547D\u540D\u4F5C\u54C1" ? "\u4F5C\u54C1\u540D\u79F0" : "\u5DE5\u4F5C\u533A\u8DEF\u5F84", h("input", { ref: input, "aria-label": dialog.title, "aria-invalid": !!dialog.error, "aria-describedby": "dd-dialog-help-" + sessionId, defaultValue: dialog.value, disabled: dialog.busy, maxLength: dialog.title.includes("\u6587\u5B57") ? 1e4 : 4096 })), h("p", { id: "dd-dialog-help-" + sessionId, className: dialog.error ? "dd-error" : "dd-muted", role: dialog.error ? "alert" : void 0 }, dialog.error || (dialog.title.includes("\u6587\u5B57") ? "" : dialog.title === "\u91CD\u547D\u540D\u4F5C\u54C1" ? "" : "\u4F8B\u5982 \u4F5C\u54C1.svg")), h("div", { className: "dd-dialog-actions" }, button("\u53D6\u6D88", close, { disabled: dialog.busy }), h("button", { type: "submit", disabled: dialog.busy }, dialog.busy ? "\u5904\u7406\u4E2D\u2026" : dialog.title === "\u6253\u5F00\u4F5C\u54C1" ? "\u6253\u5F00" : dialog.title === "\u53E6\u5B58\u4E3A" ? "\u4FDD\u5B58" : dialog.title === "\u91CD\u547D\u540D\u4F5C\u54C1" ? "\u91CD\u547D\u540D" : "\u5E94\u7528"))))
      );
    }
    function filename2(path, ext) {
      return (path || "drawing").split(/[\/]/).pop().replace(/.svg$/i, "") + "." + ext;
    }
    function download(data, name, type = "image/svg+xml") {
      const url = URL.createObjectURL(new Blob([data], { type })), a = document.createElement("a");
      a.href = url;
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1e3);
    }
    function downloadPNG(doc, name, set) {
      const url = URL.createObjectURL(new Blob([toSVG(doc)], { type: "image/svg+xml" })), img = new Image();
      img.onload = () => {
        try {
          const c = document.createElement("canvas");
          c.width = doc.width;
          c.height = doc.height;
          c.getContext("2d").drawImage(img, 0, 0);
          c.toBlob((b) => b ? download(b, name, "image/png") : set({ status: "PNG \u5BFC\u51FA\u5931\u8D25" }), "image/png");
        } catch {
          set({ status: "PNG \u5BFC\u51FA\u5931\u8D25" });
        } finally {
          URL.revokeObjectURL(url);
        }
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        set({ status: "PNG \u5BFC\u51FA\u5931\u8D25" });
      };
      img.src = url;
    }
    return Body;
  }

  // client.js
  window.__ModuleLoader__.load({ id: "dsh-drawing", factory(require2) {
    const { createElement: h, useEffect, useSyncExternalStore } = require2("react"), models = /* @__PURE__ */ new Map();
    function model(sid) {
      if (!models.has(sid)) models.set(sid, createDrawingModel(sid));
      return models.get(sid);
    }
    return { inject: ["slots", "sidebarRightTabs", "sidebarRight"], apply(ctx) {
      const key = "dsh-drawing", kind = "drawing", show = (sid) => ctx.sidebarRight.openTabIn(sid, kind), slot = (name, attrs2, body) => ctx.effect(() => ctx.slots.inject(name, () => ctx.slots.register({ name, ...attrs2 }, body)));
      const icon = ({ size = 22, className }) => h("svg", { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round", className, "aria-hidden": true }, h("path", { d: "M12 3a9 9 0 1 0 0 18h1a2 2 0 0 0 1.4-3.4 1.5 1.5 0 0 1 1.1-2.6H18a3 3 0 0 0 3-3 9 9 0 0 0-9-9z M7.5 10h.01 M10 6.8h.01 M14 6.8h.01 M17 10h.01" }));
      ctx.effect(() => ctx.sidebarRightTabs.register({ id: key, kind, title: () => "\u7ED8\u753B", keepMounted: true, guide: [{ id: "drawing", order: 42, title: () => "\u7ED8\u753B", description: () => "\u8349\u7ED8\u5E76\u8BA9 AI \u5E2E\u4F60\u5B8C\u6210\u753B\u9762", icon }] }));
      ctx.effect(() => ctx.sidebarRight.registerCloseHandler(kind, (sid) => {
        const m = models.get(sid);
        if (m) m.visibility(false);
      }));
      function Entry({ sessionId }) {
        useEffect(() => {
          const m = model(sessionId);
          let stop = false, timer;
          async function poll() {
            try {
              const j = await m.call("poll");
              if (j.id && !stop) await deliverDrawingJob(m.call, j.id, async () => {
                let result = stop ? { error: "\u4F1A\u8BDD\u5DF2\u5207\u6362" } : await m.run(j, () => !stop);
                if (stop) result = { error: "\u4F1A\u8BDD\u5DF2\u5207\u6362" };
                if (result.success && ["state", "open", "draw"].includes(j.args.action)) {
                  m.visibility(true);
                  show(sessionId);
                }
                if (result.success && j.args.action === "close") {
                  for (const tab of ctx.sidebarRight.tabsIn(sessionId).filter((t) => t.kind === kind)) ctx.sidebarRight.closeIn(sessionId, tab.id);
                  if (ctx.sidebarRight.tabsIn(sessionId).some((t) => t.kind === kind)) {
                    m.visibility(true);
                    result = { error: "\u65E0\u6CD5\u6536\u8D77\u753B\u5E03" };
                  }
                }
                return result;
              });
            } catch (e) {
              if (!stop) m.set({ aiStatus: "error", aiNotice: e.message });
            } finally {
              if (!stop) timer = setTimeout(poll, 700);
            }
          }
          void m.view().catch((e) => m.set({ aiStatus: "error", aiNotice: e.message }));
          void poll();
          return () => {
            stop = true;
            clearTimeout(timer);
          };
        }, [sessionId]);
        return null;
      }
      const Body = createDrawingUI(require2("react"), model, show, (text, actions) => actions?.insertText ? actions.insertText(text) !== false : !!actions?.insertQuote?.(text, { label: "\u5F53\u524D\u753B\u5E03", title: "\u5F53\u524D\u753B\u5E03", body: text }));
      slot("conversation.session.header.actions", { id: key }, Entry);
      slot("conversation.hero.options", { id: key }, Entry);
      slot("sidebar.right.pane.tab", { key }, Body);
      slot("sidebar.right.pane.tab.title", { key }, ({ sessionId }) => {
        const m = model(sessionId);
        useSyncExternalStore(m.sub, () => m.s);
        return h("span", null, m.s.displayName.replace(/\.svg$/i, "") || "\u7ED8\u753B");
      });
    } };
  } });
})();
