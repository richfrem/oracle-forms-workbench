const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeElement(tag) {
  return {
    tagName: tag.toUpperCase(),
    className: '',
    children: [],
    dataset: {},
    style: {},
    attributes: {},
    value: '',
    textContent: '',
    disabled: false,
    append(...nodes) { this.children.push(...nodes); },
    setAttribute(k, v) { this.attributes[k] = String(v); },
    addEventListener() {},
  };
}

test('FormsPreview populates <select> from design-time <ListItemElement> even when runtimeLists entry is empty', () => {
  const src = fs.readFileSync('ui/preview.js', 'utf8');
  const win = {};
  const ctx = vm.createContext({
    window: win,
    document: { createElement: makeElement },
  });
  vm.runInContext(src, ctx);
  const preview = new win.FormsPreview();
  preview.runtimeLists = { 'LOGON.DB_LIST': [] };
  const el = preview.control(
    { name: 'LOGON' },
    {
      name: 'DB_LIST',
      itemType: 'List Item',
      listElements: [
        { name: 'DEV', value: 'DEV' },
        { name: 'TEST', value: 'TEST' },
      ],
    },
    0,
  );
  const select = el.children[0];
  assert.equal(select.tagName, 'SELECT');
  assert.deepEqual(
    select.children.map(o => ({ text: o.textContent, value: o.value })),
    [
      { text: '', value: '' },
      { text: 'DEV', value: 'DEV' },
      { text: 'TEST', value: 'TEST' },
    ],
  );
});

test('FormsPreview renders editable <input> with <datalist> for Combo Box or empty List Item', () => {
  const src = fs.readFileSync('ui/preview.js', 'utf8');
  const win = {};
  const ctx = vm.createContext({
    window: win,
    document: { createElement: makeElement },
  });
  vm.runInContext(src, ctx);
  const preview = new win.FormsPreview();
  const emptyList = preview.control(
    { name: 'LOGON' },
    { name: 'DATABASE', itemType: 'List Item', listElements: [] },
    0,
  );
  assert.equal(emptyList.children[0].tagName, 'INPUT');

  const combo = preview.control(
    { name: 'LOGON' },
    {
      name: 'DATABASE',
      itemType: 'List Item',
      extraAttrs: { ListStyle: 'Combo Box' },
      listElements: [{ name: 'DEV', value: 'DEV' }],
    },
    0,
  );
  assert.equal(combo.children[0].tagName, 'DATALIST');
  assert.equal(combo.children[1].tagName, 'INPUT');
  assert.equal(combo.children[1].attributes.list, combo.children[0].id);
});

test('styles.css defines centered modal-dialog layout over MDI viewport', () => {
  const css = fs.readFileSync('ui/styles.css', 'utf8');
  assert.match(css, /\.canvas-viewport\.has-modal-dialog\s*\{[^}]*align-items:\s*center[^}]*justify-content:\s*center/s);
  assert.match(css, /\.oracle-window-shell\.modal-dialog\s*\{/);
});
