/* MDI desktop of a live form session: draws the form's windows where the runtime says they are.
 *
 * Purpose: browser counterpart of the Forms applet's MDI window (child windows, titles, stacking, modality,
 *   suspended forms behind a called form, toolbar canvas, status line).
 * Key Input Dependencies: session state `windows` / `views` / `forms` / `mdiTitle`; a module index; callbacks from
 *   app.js (`compose`, `hydrate`, `scale`).
 * Index: FormsMdi, shownWindows, contentCanvas, windowChrome, windowRect, recordLine, hintFor, accessKeyHtml,
 *   render, drawWindow, drawToolbar, restack, makeDraggable, restoreFocus, focusedControl, clear
 */
window.FormsMdi = class FormsMdi {
  static MIN_WIDTH = 1020;
  static MIN_HEIGHT = 600;

  constructor(root, deps) {
    this.root = root;
    this.deps = deps;
    /** Drag offsets the user applied: `form/window` -> {dx, dy}. */
    this.moved = new Map();
    /** Last drawn windows of every form, kept behind the active one: form key -> element. */
    this.layers = new Map();
    this.pointerDown = false;
    this.pending = null;
    root.addEventListener?.('pointerdown', () => { this.pointerDown = true; }, true);
    const released = () => {
      this.pointerDown = false;
      // Let the click that ends this press reach its control before the windows are redrawn.
      if (this.pending) setTimeout(() => this.flush(), 0);
    };
    globalThis.addEventListener?.('pointerup', released, true);
    globalThis.addEventListener?.('pointercancel', released, true);
  }

  /** Visible windows, bottom to top, joined with their design-time definition. */
  static shownWindows(state, mod) {
    const design = new Map((mod?.windows || []).map(w => [w.name.toUpperCase(), w]));
    return (state?.windows || [])
      .filter(w => w.visible && w.state !== 'MINIMIZE')
      .map(w => ({ ...w, design: design.get(w.name.toUpperCase()) || {} }));
  }

  /** Content canvas shown in a window: the runtime's choice, else the primary canvas, else the first content canvas. */
  static contentCanvas(mod, win) {
    const canvases = mod?.canvases || [];
    const byName = name => name && canvases.find(c => c.name.toUpperCase() === String(name).toUpperCase());
    return byName(win.canvas) || byName(win.design?.primaryCanvas)
      || canvases.find(c => (c.windowName || '').toUpperCase() === win.name.toUpperCase() && (c.canvasType || 'Content') === 'Content')
      || null;
  }

  /** Title-bar buttons a window has. Dialog windows have no minimize / maximize. */
  static windowChrome(design = {}) {
    const dialog = design.modal === true || (design.windowStyle || '').toLowerCase() === 'dialog';
    return {
      minimize: !dialog && design.minimizeAllowed !== false,
      maximize: !dialog && design.maximizeAllowed !== false,
      close: design.closeAllowed !== false,
    };
  }

  /** Client rectangle in pixels. A window without a size takes its canvas's. */
  static windowRect(win, canvas, scale, offset = { dx: 0, dy: 0 }) {
    const size = (own, fromCanvas, dflt) => Math.round((own ?? fromCanvas ?? 0) * scale) || dflt;
    return {
      x: Math.max(0, Math.round((win.x || 0) * scale) + offset.dx),
      y: Math.max(0, Math.round((win.y || 0) * scale) + offset.dy),
      width: size(win.width, canvas?.width, 400),
      height: size(win.height, canvas?.height, 300),
    };
  }

  /** `Record: n/m` of the current block. */
  static recordLine(state) {
    const b = (state?.blocks || []).find(x => x.name.toUpperCase() === String(state?.cursorBlock || '').toUpperCase());
    const total = Math.max(1, b?.records?.length || 0);
    return `Record: ${(b?.currentRecord || 0) + 1}/${total}`;
  }

  /** Hint of the current item when it is displayed automatically. */
  static hintFor(state, mod) {
    const [blk, itm] = String(state?.cursorItem || '').toUpperCase().split('.');
    const item = mod?.blocks?.find(b => b.name.toUpperCase() === blk)?.items?.find(i => i.name.toUpperCase() === itm);
    const attrs = item?.extraAttrs || {};
    return String(attrs.AutoHint).toLowerCase() === 'true' ? (attrs.Hint || '') : '';
  }

  /** Button caption with its access key underlined. `escape` turns text into HTML. */
  static accessKeyHtml(label, key, escape) {
    const i = key ? label.toUpperCase().indexOf(key.toUpperCase()) : -1;
    return i < 0 ? escape(label) : `${escape(label.slice(0, i))}<u>${escape(label[i])}</u>${escape(label.slice(i + 1))}`;
  }

  static formKey(state) {
    return `${state.formId ?? 0}/${String(state.moduleName || '').toUpperCase()}`;
  }

  clear() {
    this.root.replaceChildren();
    this.layers.clear();
    this.moved.clear();
    this.pending = null;
  }

  flush() {
    const job = this.pending;
    this.pending = null;
    if (job) (this.deps.redraw || (() => this.render(job.state, job.mod, job.opts)))();
  }

  render(state, mod, opts = {}) {
    if (this.pointerDown) {
      this.pending = { state, mod, opts };
      return;
    }
    const key = FormsMdi.formKey(state);
    const focus = this.focusedControl();

    // Forms that were closed or replaced leave the desktop; suspended ones stay behind, inert.
    const open = new Map((state.forms || []).map(f => [`${f.id}/${f.name.toUpperCase()}`, f]));
    for (const k of [...this.layers.keys()]) {
      if (k !== key && open.size && !open.has(k)) this.layers.delete(k);
    }
    const layer = document.createElement('div');
    layer.className = 'mdi-layer';
    this.layers.delete(key);
    this.layers.set(key, layer);

    const windows = FormsMdi.shownWindows(state, mod);
    const modal = windows.some(w => w.design.modal);
    let right = FormsMdi.MIN_WIDTH;
    let bottom = FormsMdi.MIN_HEIGHT;
    windows.forEach((win, i) => {
      const top = i === windows.length - 1;
      const el = this.drawWindow(win, mod, key, top, modal && !win.design.modal);
      if (!el) return;
      layer.append(el.node);
      right = Math.max(right, el.rect.x + el.rect.width + 12);
      bottom = Math.max(bottom, el.rect.y + el.rect.height + 40);
    });

    const desktop = document.createElement('div');
    desktop.className = 'mdi-desktop';
    for (const [k, l] of this.layers) {
      const back = k !== key;
      l.inert = back;
      l.classList.toggle('suspended', back);
      l.hidden = back && open.get(k)?.hidden === true;
      desktop.append(l);
      right = Math.max(right, Number(l.dataset.right) || 0);
      bottom = Math.max(bottom, Number(l.dataset.bottom) || 0);
    }
    layer.dataset.right = right;
    layer.dataset.bottom = bottom;
    desktop.style.width = `${right}px`;
    desktop.style.height = `${bottom}px`;
    const toolbar = this.drawToolbar(mod);
    this.root.replaceChildren(...(toolbar ? [toolbar, desktop] : [desktop]));
    this.restoreFocus(layer, focus, state, opts);
  }

  drawWindow(win, mod, key, top, blocked) {
    const canvas = FormsMdi.contentCanvas(mod, win);
    if (!canvas) return null;
    const layout = this.deps.compose(canvas);
    const moveKey = `${key}/${win.name}`;
    const rect = FormsMdi.windowRect(win, canvas, layout.coordScale, this.moved.get(moveKey));
    const node = document.createElement('section');
    node.className = `mdi-window${top ? ' active' : ''}${win.design.modal ? ' modal' : ''}`;
    node.dataset.window = win.name;
    node.style.left = `${rect.x}px`;
    node.style.top = `${rect.y}px`;
    node.inert = blocked;

    const bar = document.createElement('header');
    bar.className = 'mdi-title';
    const title = document.createElement('span');
    title.className = 'mdi-title-text';
    title.textContent = this.deps.unescape(win.title ?? win.design.title ?? win.name);
    bar.append(title);
    const chrome = FormsMdi.windowChrome(win.design);
    for (const [name, glyph] of [['minimize', '–'], ['maximize', '□'], ['close', '×']]) {
      if (!chrome[name]) continue;
      const b = document.createElement('button');
      b.type = 'button';
      b.className = `mdi-btn ${name}`;
      b.textContent = glyph;
      b.title = name[0].toUpperCase() + name.slice(1);
      if (name === 'close') b.addEventListener('click', () => this.deps.onClose(win.name));
      else b.tabIndex = -1;
      bar.append(b);
    }
    this.makeDraggable(bar, node, moveKey);

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'mdi-canvas');
    svg.setAttribute('width', rect.width);
    svg.setAttribute('height', rect.height);
    svg.setAttribute('viewBox', `0 0 ${rect.width} ${rect.height}`);
    svg.style.background = layout.background;
    svg.innerHTML = layout.svgHtml;
    this.deps.hydrate(svg, mod);
    node.append(bar, svg);
    return { node, rect: { ...rect, height: rect.height + 26 } };
  }

  /** The form's horizontal toolbar canvas, shown under the menu bar. */
  drawToolbar(mod) {
    const name = mod?.horizontalToolbarCanvas;
    const canvas = name && (mod.canvases || []).find(c => c.name.toUpperCase() === name.toUpperCase());
    if (!canvas) return null;
    const layout = this.deps.compose(canvas);
    const strip = document.createElement('div');
    strip.className = 'mdi-toolbar';
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const w = Math.round(canvas.width * layout.coordScale);
    const h = Math.round(canvas.height * layout.coordScale);
    svg.setAttribute('width', w);
    svg.setAttribute('height', h);
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.innerHTML = layout.svgHtml;
    this.deps.hydrate(svg, mod);
    strip.append(svg);
    return strip;
  }

  makeDraggable(bar, node, moveKey) {
    bar.addEventListener('pointerdown', start => {
      if (start.target.closest('button')) return;
      const zoom = this.deps.zoom?.() || 1;
      const from = this.moved.get(moveKey) || { dx: 0, dy: 0 };
      const left = parseFloat(node.style.left);
      const topY = parseFloat(node.style.top);
      const move = e => {
        const dx = (e.clientX - start.clientX) / zoom;
        const dy = (e.clientY - start.clientY) / zoom;
        node.style.left = `${Math.max(0, left + dx)}px`;
        node.style.top = `${Math.max(0, topY + dy)}px`;
        this.moved.set(moveKey, { dx: Math.round(from.dx + dx), dy: Math.round(from.dy + dy) });
      };
      const up = () => {
        globalThis.removeEventListener('pointermove', move);
        globalThis.removeEventListener('pointerup', up);
      };
      globalThis.addEventListener('pointermove', move);
      globalThis.addEventListener('pointerup', up);
    });
  }

  focusedControl() {
    const el = document.activeElement;
    if (!el || !this.root.contains(el) || !el.dataset?.item) return null;
    const text = el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && ['text', 'password'].includes(el.type));
    return {
      id: `${el.dataset.block}.${el.dataset.item}`.toUpperCase(), record: el.dataset.record, text,
      value: text ? el.value : null, dirty: text && el.value !== el.defaultValue,
      start: text ? el.selectionStart : null, end: text ? el.selectionEnd : null,
    };
  }

  /**
   * Puts input focus where the form has it. When the event only stored a value and the form did not move the cursor,
   * the user has already tabbed on: keep the control they are in, with whatever they typed meanwhile.
   */
  restoreFocus(layer, focus, state, opts) {
    const cursor = String(state.cursorItem || '').toUpperCase();
    const controls = [...layer.querySelectorAll('input, select, textarea, button')].filter(c => c.dataset.item);
    const find = (id, record) => controls.find(c => `${c.dataset.block}.${c.dataset.item}`.toUpperCase() === id
      && (record == null || c.dataset.record === String(record)) && !c.disabled);
    const stay = focus && opts.storedItem && cursor === opts.storedItem;
    const el = stay ? find(focus.id, focus.record) : (find(cursor, opts.cursorRow ?? null) || find(cursor, null));
    if (!el) return;
    if (stay && focus.dirty) {
      el.value = focus.value;
    }
    el.focus({ preventScroll: true });
    if (stay && focus.text && el.setSelectionRange) el.setSelectionRange(focus.start, focus.end);
  }
};
