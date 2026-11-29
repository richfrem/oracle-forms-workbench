/* Interactive form controls with live database query and simulation capabilities. */
window.FormsPreview = class FormsPreview {
  constructor(onAction = () => {}, onFocus = () => {}, onEdit = () => {}) {
    this.onAction = onAction;
    this.onFocus = onFocus;
    this.onEdit = onEdit;
    this.values = new Map();
  }

  load(module) {
    this.module = module;
    this.reset();
  }

  reset() {
    this.values.clear();
  }

  setValue(blockName, itemName, row, value) {
    const key = JSON.stringify([blockName.toUpperCase(), itemName.toUpperCase(), row]);
    this.values.set(key, value);
  }

  getValue(blockName, itemName, row) {
    const key = JSON.stringify([blockName.toUpperCase(), itemName.toUpperCase(), row]);
    return this.values.get(key);
  }

  setRecord(blockName, record, row = 0) {
    if (!record) return;
    const bName = blockName.toUpperCase();
    const rowData = (record && typeof record === 'object' && record.values) ? record.values : record;
    for (const [col, val] of Object.entries(rowData)) {
      const v = val != null ? String(val) : '';
      this.values.set(JSON.stringify([bName, col.toUpperCase(), row]), v);
    }
  }

  properties(item) {
    const classes = this.module?.propertyClassDetails || [];
    const seen = new Set();
    let name = item.propertyClass;
    const dml = { ...(item.dml || {}) };
    while (name && !seen.has(name.toUpperCase()) && seen.size < 10) {
      seen.add(name.toUpperCase());
      const cls = classes.find(c => c.name.toUpperCase() === name.toUpperCase());
      if (!cls) break;
      for (const [key, value] of Object.entries(cls.item || {})) {
        if (dml[key] == null) dml[key] = value;
      }
      name = cls.propertyClass;
    }
    return dml;
  }

  control(block, item, row) {
    const bName = block.name.toUpperCase();
    const iName = item.name.toUpperCase();
    const colName = (item.columnName || '').toUpperCase();
    const key = JSON.stringify([bName, iName, row]);
    const colKey = colName ? JSON.stringify([bName, colName, row]) : null;

    const dml = this.properties(item);
    const type = (item.itemType || '').toLowerCase();
    const entities = { lt: '<', gt: '>', amp: '&', quot: '"', apos: "'" };
    const rtProps = this.runtimeItemProps?.[`${block.name}.${item.name}`.toUpperCase()];
    const rtFlag = (v, dflt) => v == null ? dflt : (v === true || String(v).toUpperCase() === 'TRUE' || Number(v) === 1 || Number(v) === 4);
    const rawLabel = rtProps?.LABEL != null && rtProps.LABEL !== '' ? String(rtProps.LABEL) : (item.label || item.prompt || item.name);
    const label = rawLabel.replace(/&(lt|gt|amp|quot|apos);/g, (_, name) => entities[name]);
    const button = type.includes('button') || item.name.toUpperCase().startsWith('BTN');
    const checkbox = type.includes('check');
    const radio = type.includes('radio');
    const rtListKey = `${block.name}.${item.name}`.toUpperCase();
    const rtList = this.runtimeLists?.[rtListKey];
    const hasDesignList = Array.isArray(item.listElements) && item.listElements.length > 0;
    const hasRuntimeList = Array.isArray(rtList) && rtList.length > 0;
    const isList = type.includes('list') || hasDesignList || hasRuntimeList;

    if (!this.values.has(key)) {
      let initial = '';
      if (colKey && this.values.has(colKey)) {
        initial = this.values.get(colKey);
      } else {
        initial = dml.initialValue || '';
      }
      this.values.set(key, checkbox || radio ? /^(true|yes|y|1)$/i.test(initial) : initial);
    }
    const wrapper = document.createElement('div');
    wrapper.className = 'preview-widget';
    let control;
    if (button) {
      control = document.createElement('button');
      control.type = 'button';
      control.textContent = label;
      control.disabled = !rtFlag(rtProps?.ENABLED, item.enabled !== false);
      control.addEventListener('click', () => this.onAction(block, item, row));
    } else if (isList) {
      const curVal = this.values.get(key) || (colKey ? this.values.get(colKey) : null);
      // Elements set at run time (ADD_LIST_ELEMENT, POPULATE_LIST) win over the design-time ones.
      const elements = (hasRuntimeList
        ? rtList
        : (item.listElements || []).map(e => ({
            label: e.name || e.label || String(e.value ?? ''),
            value: e.value ?? e.name ?? '',
          }))).filter(el => el.label !== '' || el.value !== '');
      const listStyle = (item.listStyle || item.extraAttrs?.ListStyle || '').toLowerCase();
      const isCombo = listStyle.includes('combo') || elements.length === 0;
      if (isCombo) {
        control = document.createElement('input');
        control.type = 'text';
        control.value = curVal == null ? '' : String(curVal);
        if (dml.maximumLength > 0) control.maxLength = dml.maximumLength;
        if (elements.length > 0) {
          const listId = `ofw-datalist-${block.name}-${item.name}-${row}`.replace(/[^a-zA-Z0-9_-]/g, '_');
          const datalist = document.createElement('datalist');
          datalist.id = listId;
          for (const el of elements) {
            const o = document.createElement('option');
            o.value = String(el.value);
            if (el.label && el.label !== String(el.value)) o.textContent = el.label;
            datalist.append(o);
          }
          control.setAttribute('list', listId);
          wrapper.append(datalist);
        }
        control.addEventListener('input', () => this.values.set(key, control.value));
        control.addEventListener('change', () => this.onEdit(block, item, row, control.value));
        control.title = 'Combo box';
      } else {
        control = document.createElement('select');
        const blank = document.createElement('option');
        blank.textContent = '';
        blank.value = '';
        control.append(blank);
        for (const el of elements) {
          const o = document.createElement('option');
          o.textContent = el.label;
          o.value = el.value;
          control.append(o);
        }
        const curStr = curVal == null ? '' : String(curVal);
        const match = elements.find(el => String(el.value) === curStr)
          || elements.find(el => String(el.value).toUpperCase() === curStr.toUpperCase());
        control.value = match ? String(match.value) : '';
        control.addEventListener('change', () => {
          this.values.set(key, control.value);
          this.onEdit(block, item, row, control.value);
        });
        control.title = 'List item';
      }
    } else {
      const scaledH = (item.height || 0) * (this.coordScale || 1);
      const isMultiline = !checkbox && !radio && (
        item.multiLine === true || dml.multiLine === true || item.showVerticalScrollbar === true || scaledH >= 40
      );
      if (isMultiline) {
        control = document.createElement('textarea');
        control.style.whiteSpace = 'pre-wrap';
        control.style.resize = 'none';
        control.style.overflowY = 'auto';
        control.style.fontFamily = 'inherit';
        control.style.fontSize = 'inherit';
        control.style.width = '100%';
        control.style.height = '100%';
        control.style.boxSizing = 'border-box';
      } else {
        control = document.createElement('input');
        control.type = checkbox ? 'checkbox' : radio ? 'radio' : (item.concealData ? 'password' : 'text');
      }
      if (checkbox || radio) {
        control.checked = !!this.values.get(key);
        control.addEventListener('change', () => {
          this.values.set(key, control.checked);
          this.onEdit(block, item, row, control.checked);
        });
      } else {
        const curVal = this.values.get(key) != null ? this.values.get(key) : (colKey ? this.values.get(colKey) : '');
        control.value = curVal != null ? curVal : '';
        control.readOnly = type.includes('display') || dml.keyboardNavigable === false ||
          (item.propertyClass || '').toUpperCase().includes('NONENTERABLE');
        if (dml.maximumLength > 0) control.maxLength = dml.maximumLength;
        control.addEventListener('input', () => this.values.set(key, control.value));
        // Leaving the field commits the value (and fires WHEN-VALIDATE-ITEM in a live session).
        control.addEventListener('change', () => this.onEdit(block, item, row, control.value));
      }
      if (radio) {
        control.disabled = true;
        control.title = 'Radio choices are not available in the parsed index.';
      }
    }
    const normColor = (c) => {
      if (!c) return null;
      const s = String(c).trim();
      const lower = s.toLowerCase();
      if (!s || ['automatic', 'default', 'transparent', 'none'].includes(lower)) return null;
      const m = /^r(\d+)g(\d+)b(\d+)$/i.exec(s);
      if (m) {
        const scale = (Number(m[1]) <= 100 && Number(m[2]) <= 100 && Number(m[3]) <= 100 && s === lower) ? 2.55 : 1;
        return `rgb(${Math.round(Number(m[1]) * scale)}, ${Math.round(Number(m[2]) * scale)}, ${Math.round(Number(m[3]) * scale)})`;
      }
      return s;
    };
    const bg = normColor(item.backColor);
    const fg = normColor(item.foreColor);
    if (bg) control.style.background = bg;
    if (fg) control.style.color = fg;
    if (item.fontName) control.style.fontFamily = item.fontName;
    if (item.fontSize && item.fontSize > 0) {
      const pxSize = item.fontSize >= 100 ? Math.max(8, Math.round((item.fontSize / 100) * 1.25)) : item.fontSize;
      control.style.fontSize = `${pxSize}px`;
    }
    if (item.fontWeight) control.style.fontWeight = item.fontWeight.toLowerCase();
    if (item.fontStyle) control.style.fontStyle = item.fontStyle.toLowerCase();
    if (item.justification) {
      const j = item.justification.toLowerCase();
      control.style.textAlign = (j === 'end' || j === 'right') ? 'right' : (j === 'center' ? 'center' : 'left');
    }
    if (item.caseRestriction) {
      const cr = item.caseRestriction.toLowerCase();
      if (cr === 'upper') control.style.textTransform = 'uppercase';
      else if (cr === 'lower') control.style.textTransform = 'lowercase';
    }
    control.disabled = control.disabled || item.enabled === false || dml.enabled === false;
    control.setAttribute('aria-label', `${block.name}.${item.name}, record ${row + 1}`);
    control.dataset.block = block.name;
    control.dataset.item = item.name;
    control.dataset.record = row;
    control.addEventListener('focus', () => this.onFocus(block, item, row));
    wrapper.append(control);
    if (checkbox || radio) {
      const text = document.createElement('span');
      text.textContent = label;
      wrapper.append(text);
    }
    return wrapper;
  }
};
