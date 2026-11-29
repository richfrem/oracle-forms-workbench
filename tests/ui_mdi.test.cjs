// Purpose: pure helpers of the live MDI desktop (ui/mdi.js) and the control commit rules (ui/preview.js).
// Key Input Dependencies: ui/mdi.js, ui/preview.js. Index: load, listener element, tests.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function load(file, extra = {}) {
  const window = {};
  vm.runInContext(fs.readFileSync(file, 'utf8'), vm.createContext({ window, ...extra }));
  return window;
}

const { FormsMdi } = load('ui/mdi.js');

const mod = {
  windows: [{ name: 'W1', title: 'One', primaryCanvas: 'C2' }, { name: 'W2', modal: true }],
  canvases: [
    { name: 'C1', windowName: 'W1', canvasType: 'Content', width: 9000, height: 4000 },
    { name: 'C2', windowName: 'W1', canvasType: 'Content' },
    { name: 'T', windowName: 'W2', canvasType: 'Horizontal Toolbar' },
    { name: 'C3', windowName: 'W2' },
  ],
  blocks: [{ name: 'B', items: [{ name: 'I', extraAttrs: { AutoHint: 'true', Hint: 'Pick one' } }] }],
};

test('shown windows keep the runtime stacking order and carry their design', () => {
  const state = { windows: [{ name: 'W2', visible: true }, { name: 'W1', visible: true }, { name: 'X', visible: false }] };
  const shown = FormsMdi.shownWindows(state, mod);
  assert.deepEqual([...shown].map(w => w.name), ['W2', 'W1']);
  assert.equal(shown[0].design.modal, true);
});

test('the content canvas is the runtime one, else the primary, else the first content canvas', () => {
  assert.equal(FormsMdi.contentCanvas(mod, { name: 'W1', canvas: 'c1', design: mod.windows[0] }).name, 'C1');
  assert.equal(FormsMdi.contentCanvas(mod, { name: 'W1', design: mod.windows[0] }).name, 'C2');
  assert.equal(FormsMdi.contentCanvas(mod, { name: 'W2', design: {} }).name, 'C3');
});

test('dialogs have no minimize or maximize and windows can refuse every button', () => {
  assert.deepEqual({ ...FormsMdi.windowChrome({ windowStyle: 'Dialog' }) }, { minimize: false, maximize: false, close: true });
  assert.deepEqual({ ...FormsMdi.windowChrome({ minimizeAllowed: false, maximizeAllowed: false, closeAllowed: false }) }, { minimize: false, maximize: false, close: false });
  assert.deepEqual({ ...FormsMdi.windowChrome({}) }, { minimize: true, maximize: true, close: true });
});

test('window rectangles scale design units, add the drag offset and fall back to the canvas size', () => {
  const scale = 96 / 2.54 / 1000;
  const r = FormsMdi.windowRect({ x: 6000, y: 3000, width: null, height: 4600 }, mod.canvases[0], scale, { dx: 10, dy: 0 });
  assert.deepEqual({ ...r }, { x: 237, y: 113, width: 340, height: 174 });
});

test('record line, automatic hint and access key', () => {
  const state = { cursorBlock: 'B', cursorItem: 'B.I', blocks: [{ name: 'B', currentRecord: 1, records: [{}, {}, {}] }] };
  assert.equal(FormsMdi.recordLine(state), 'Record: 2/3');
  assert.equal(FormsMdi.recordLine({ blocks: [] }), 'Record: 1/1');
  assert.equal(FormsMdi.hintFor(state, mod), 'Pick one');
  assert.equal(FormsMdi.accessKeyHtml('Help', 'H', t => t), '<u>H</u>elp');
  assert.equal(FormsMdi.accessKeyHtml('OK', '', t => t), 'OK');
});

test('a field commits once, upper-cased when required, and never because a redraw removed it', () => {
  const { FormsPreview } = load('ui/preview.js');
  const sent = [];
  const p = new FormsPreview(() => {}, () => {}, (b, i, r, v) => sent.push(v));
  const on = {};
  const control = { value: '', addEventListener: (e, f) => { on[e] = f; } };
  p.commitOnLeave(control, { name: 'B' }, { name: 'I', extraAttrs: { CaseRestriction: 'Upper' } }, 0);
  control.value = 'abc';
  p.redrawing = true;
  on.blur();
  assert.deepEqual(sent, []);
  p.redrawing = false;
  on.change();
  on.blur();
  assert.deepEqual(sent, ['ABC']);
});

test('font weights and visual attributes resolve by name', () => {
  const { FormsPreview } = load('ui/preview.js');
  assert.equal(FormsPreview.cssWeight('Demibold'), 'bold');
  assert.equal(FormsPreview.cssWeight('Medium'), 'normal');
  assert.equal(FormsPreview.cssWeight(null), null);
  const p = new FormsPreview();
  p.module = { visualAttributeDetails: [{ name: 'ALARM', backColor: 'red' }] };
  assert.equal(p.visualAttribute('alarm').backColor, 'red');
  assert.ok(!p.visualAttribute('DEFAULT'));
});
