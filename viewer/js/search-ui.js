/**
 * Epic Space — Reusable Command & Search Palette UI (`/` or `Ctrl+K`)
 * Works cleanly across multi-room 360 Tour (`pano.html`) and 3D Living Twin (`model.html`).
 */

const FILTER_CHIPS = [
  { id: 'all', label: 'All' },
  { id: 'rooms', label: 'Rooms' },
  { id: 'stations', label: 'Stations' },
  { id: 'furniture', label: 'Furniture' },
  { id: 'appliance', label: 'Appliances' },
  { id: 'portal', label: 'Portals' },
  { id: 'architecture', label: 'Architecture' },
  { id: 'decor', label: 'Decor' },
  { id: 'utility', label: 'Utility' },
];

function injectStyles() {
  if (document.getElementById('epic-search-styles')) return;
  const style = document.createElement('style');
  style.id = 'epic-search-styles';
  style.textContent = `
    #epic-search-backdrop {
      display: none; position: fixed; inset: 0; z-index: 2000;
      background: rgba(6, 10, 18, 0.72); backdrop-filter: blur(10px);
      align-items: flex-start; justify-content: center; padding-top: min(12vh, 96px);
    }
    #epic-search-backdrop.open { display: flex; }
    #epic-search-modal {
      width: min(94vw, 620px); max-height: 76vh; display: flex; flex-direction: column;
      background: rgba(15, 20, 32, 0.94); border: 1px solid rgba(255, 255, 255, 0.16);
      border-radius: 18px; box-shadow: 0 28px 70px rgba(0, 0, 0, 0.7);
      color: #f1f5f9; font-family: system-ui, -apple-system, Segoe UI, sans-serif; overflow: hidden;
    }
    .es-head {
      display: flex; align-items: center; gap: 10px; padding: 14px 16px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    }
    .es-icon { color: #ffd479; font-size: 16px; }
    #epic-search-input {
      flex: 1; background: transparent; border: 0; outline: none; color: #fff;
      font: 500 15px system-ui, sans-serif;
    }
    #epic-search-input::placeholder { color: rgba(241, 245, 249, 0.45); }
    .es-kbd {
      font: 600 11px ui-monospace, monospace; color: rgba(241, 245, 249, 0.65);
      background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14);
      padding: 3px 7px; border-radius: 6px;
    }
    .es-chips {
      display: flex; gap: 6px; flex-wrap: nowrap; overflow-x: auto; padding: 9px 14px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    .es-chip {
      flex: 0 0 auto; border: 1px solid rgba(255, 255, 255, 0.14); background: rgba(255, 255, 255, 0.05);
      color: rgba(241, 245, 249, 0.8); border-radius: 999px; padding: 4px 11px;
      font: 600 11px system-ui, sans-serif; cursor: pointer;
    }
    .es-chip.active {
      border-color: #ffd479; color: #ffd479; background: rgba(255, 212, 121, 0.14);
    }
    #epic-search-results {
      flex: 1; overflow-y: auto; padding: 8px;
    }
    .es-item {
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 9px 12px; border-radius: 11px; cursor: pointer; border: 1px solid transparent;
    }
    .es-item.selected, .es-item:hover {
      background: rgba(88, 166, 255, 0.12); border-color: rgba(88, 166, 255, 0.35);
    }
    .es-main { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .es-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
    .es-text { min-width: 0; }
    .es-title { font: 600 13px system-ui, sans-serif; color: #f8fafc; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .es-sub { font: 500 11px system-ui, sans-serif; color: rgba(241, 245, 249, 0.58); margin-top: 2px; }
    .es-actions { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
    .es-dist { font: 600 11px ui-monospace, monospace; color: rgba(241, 245, 249, 0.55); margin-right: 4px; }
    .es-btn {
      border: 1px solid rgba(255, 255, 255, 0.18); background: rgba(255, 255, 255, 0.06);
      color: #f1f5f9; border-radius: 8px; padding: 5px 9px; font: 600 11px system-ui, sans-serif; cursor: pointer;
    }
    .es-btn.route { border-color: rgba(255, 212, 121, 0.5); color: #ffd479; background: rgba(255, 212, 121, 0.12); }
    .es-btn.jump { border-color: rgba(88, 166, 255, 0.45); color: #7dd3fc; background: rgba(88, 166, 255, 0.12); }
    .es-foot {
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      padding: 8px 14px; border-top: 1px solid rgba(255, 255, 255, 0.08);
      font: 500 11px system-ui, sans-serif; color: rgba(241, 245, 249, 0.5);
    }
    .es-empty { text-align: center; padding: 28px 16px; color: rgba(241, 245, 249, 0.5); font-size: 13px; }
  `;
  document.head.appendChild(style);
}

export function createSearchUI({
  getIndex,
  getCurrentStationId,
  onRoute,
  onJump,
  triggerButtons = [],
  routeLabel = 'Route Here',
  jumpLabel = 'Jump Directly',
} = {}) {
  injectStyles();

  const backdrop = document.createElement('div');
  backdrop.id = 'epic-search-backdrop';
  backdrop.innerHTML = `
    <div id="epic-search-modal" role="dialog" aria-modal="true" aria-label="Search rooms, stations, and POIs">
      <div class="es-head">
        <span class="es-icon">⌕</span>
        <input id="epic-search-input" type="search" autocomplete="off" placeholder="Search rooms, stations, furniture, appliances, tags..." />
        <span class="es-kbd">ESC</span>
      </div>
      <div class="es-chips" id="epic-search-chips"></div>
      <div id="epic-search-results"></div>
      <div class="es-foot">
        <span>↑/↓ navigate · Enter: ${routeLabel} · Shift+Enter: ${jumpLabel}</span>
        <span id="epic-search-count">0 matches</span>
      </div>
    </div>
  `;
  document.body.appendChild(backdrop);

  const inputEl = backdrop.querySelector('#epic-search-input');
  const chipsEl = backdrop.querySelector('#epic-search-chips');
  const resultsEl = backdrop.querySelector('#epic-search-results');
  const countEl = backdrop.querySelector('#epic-search-count');

  let activeCategory = 'all';
  let selectedIdx = 0;
  let currentMatches = [];

  function renderChips() {
    chipsEl.replaceChildren();
    FILTER_CHIPS.forEach((chip) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'es-chip' + (chip.id === activeCategory ? ' active' : '');
      btn.textContent = chip.label;
      btn.addEventListener('click', () => {
        activeCategory = chip.id;
        selectedIdx = 0;
        renderChips();
        renderResults();
      });
      chipsEl.appendChild(btn);
    });
  }

  function renderResults() {
    const idx = getIndex?.();
    if (!idx) {
      resultsEl.innerHTML = '<div class="es-empty">Spatial index loading…</div>';
      return;
    }
    const fromStationId = getCurrentStationId?.() || null;
    currentMatches = idx.search(inputEl.value, { category: activeCategory, fromStationId });
    if (selectedIdx >= currentMatches.length) selectedIdx = Math.max(0, currentMatches.length - 1);
    countEl.textContent = `${currentMatches.length} match${currentMatches.length === 1 ? '' : 'es'}`;

    if (!currentMatches.length) {
      resultsEl.innerHTML = '<div class="es-empty">No matching rooms, stations, or POIs.</div>';
      return;
    }

    resultsEl.replaceChildren();
    currentMatches.slice(0, 40).forEach((item, i) => {
      const row = document.createElement('div');
      row.className = 'es-item' + (i === selectedIdx ? ' selected' : '');
      row.dataset.id = item.id;

      const main = document.createElement('div');
      main.className = 'es-main';
      const dot = document.createElement('span');
      dot.className = 'es-dot';
      dot.style.background = item.color || '#ffd479';

      const text = document.createElement('div');
      text.className = 'es-text';
      const title = document.createElement('div');
      title.className = 'es-title';
      title.textContent = item.title;
      const sub = document.createElement('div');
      sub.className = 'es-sub';
      sub.textContent = item.subtitle;
      text.append(title, sub);
      main.append(dot, text);

      const actions = document.createElement('div');
      actions.className = 'es-actions';
      if (item.distanceM !== null && Number.isFinite(item.distanceM)) {
        const dist = document.createElement('span');
        dist.className = 'es-dist';
        dist.textContent = `${item.distanceM.toFixed(1)}m`;
        actions.appendChild(dist);
      }

      const routeBtn = document.createElement('button');
      routeBtn.type = 'button';
      routeBtn.className = 'es-btn route';
      routeBtn.textContent = routeLabel;
      routeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        close();
        onRoute?.(item);
      });

      const jumpBtn = document.createElement('button');
      jumpBtn.type = 'button';
      jumpBtn.className = 'es-btn jump';
      jumpBtn.textContent = jumpLabel;
      jumpBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        close();
        onJump?.(item);
      });

      actions.append(routeBtn, jumpBtn);
      row.append(main, actions);
      row.addEventListener('click', () => {
        selectedIdx = i;
        close();
        onRoute?.(item);
      });
      resultsEl.appendChild(row);
    });
  }

  function open(initialQuery = '') {
    backdrop.classList.add('open');
    if (initialQuery) inputEl.value = initialQuery;
    selectedIdx = 0;
    renderChips();
    renderResults();
    requestAnimationFrame(() => {
      inputEl.focus();
      inputEl.select();
    });
  }

  function close() {
    backdrop.classList.remove('open');
  }

  function isOpen() {
    return backdrop.classList.contains('open');
  }

  inputEl.addEventListener('input', () => {
    selectedIdx = 0;
    renderResults();
  });

  inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
      return;
    }
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (currentMatches.length) {
        selectedIdx = (selectedIdx + 1) % Math.min(40, currentMatches.length);
        renderResults();
        resultsEl.children[selectedIdx]?.scrollIntoView({ block: 'nearest' });
      }
      return;
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (currentMatches.length) {
        const len = Math.min(40, currentMatches.length);
        selectedIdx = (selectedIdx - 1 + len) % len;
        renderResults();
        resultsEl.children[selectedIdx]?.scrollIntoView({ block: 'nearest' });
      }
      return;
    }
    if (e.key === 'Enter') {
      e.preventDefault();
      const item = currentMatches[selectedIdx];
      if (!item) return;
      close();
      if (e.shiftKey) onJump?.(item);
      else onRoute?.(item);
    }
  });

  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) close();
  });

  window.addEventListener('keydown', (e) => {
    const tag = document.activeElement?.tagName;
    const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (isOpen()) close(); else open();
    } else if (!typing && e.key === '/' && !isOpen()) {
      e.preventDefault();
      open();
    } else if (isOpen() && e.key === 'Escape') {
      e.preventDefault();
      close();
    }
  });

  triggerButtons.forEach((el) => {
    if (el) el.addEventListener('click', () => open());
  });

  return { open, close, isOpen, refresh: renderResults };
}
