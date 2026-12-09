(() => {
  'use strict';

  const TOKEN_NAMES = {
    Brobnar: 'Warrior', Dis: 'Snare', Logos: 'Chronicler', Mars: 'Rebel',
    Sanctum: 'Defender', Shadows: 'Prowler', Untamed: 'Twilight Pixie',
    Saurian: 'Senator', StarAlliance: 'Cadet', Unfathomable: 'Cultist',
    Ekwidon: 'Trader', Geistoid: 'Minion', Skyborn: 'Corsair',
    IronyxRebels: 'Minutemartian', Redemption: 'Sentinel',
  };
  const HOUSE_LABELS = { StarAlliance: 'Star Alliance', IronyxRebels: 'Ironyx Rebels' };
  const HOUSE_ICON_FILENAMES = { StarAlliance: 'star-alliance.png', IronyxRebels: 'rebels.png' };
  const PRESET_LABELS = {
    full: 'Classic seven-house',
    expanded: 'Expanded ten-house',
    'old-school': 'Old School · CotA + AoA',
    'aember-skies': 'Aember Skies',
  };
  const HOUSE_COLORS = {
    Brobnar: '#c63826', Dis: '#782c8a', Logos: '#2a7dc2', Mars: '#58a848',
    Sanctum: '#2c6cb0', Shadows: '#484c56', Untamed: '#36803e',
    Saurian: '#ba8a24', StarAlliance: '#269aa8', Unfathomable: '#204c7a',
    Ekwidon: '#a85c2a', Geistoid: '#5c766e', Skyborn: '#6092cc',
    IronyxRebels: '#8a5634', Redemption: '#a4344a',
  };
  const ENHANCEMENT_KEYS = [
    'Enh.Amber', 'Enh.Capture', 'Enh.Draw', 'Enh.Damage', 'Enh.Discard', 'Enh.Power',
  ];
  const $ = (selector) => document.querySelector(selector);
  const elements = {
    loadStatus: $('#load-status'),
    preset: $('#preset-select'),
    players: $('#players-select'),
    seed: $('#seed-input'),
    start: $('#start-draft'),
    draftProgress: $('#draft-progress'),
    packTitle: $('#pack-title'),
    packCount: $('#pack-count'),
    packGrid: $('#pack-grid'),
    packEmpty: $('#pack-empty'),
    picks: $('#pick-summary'),
    pickTotal: $('#pick-total'),
    openDeckbuilder: $('#open-deckbuilder'),
    draftExports: $('#draft-exports'),
    downloadDraft: $('#download-draft'),
    downloadBotPicks: $('#download-bot-picks'),
    houseChoices: $('#house-choices'),
    houseCount: $('#deck-house-count'),
    deckStatus: $('#deck-status'),
    comparisonBoard: $('#comparison-board'),
    downloadDeck: $('#download-deck'),
    preview: $('#card-preview'),
    previewImageWrap: $('#preview-image-wrap'),
    previewCaption: $('#preview-caption'),
    previewLinked: $('#preview-linked'),
    previewLinkedList: $('#preview-linked-list'),
  };

  const state = {
    data: null,
    preset: elements.preset.value,
    pool: [],
    players: [],
    botLogs: [],
    packs: [],
    playerCount: 4,
    round: 0,
    pick: 0,
    humanIndex: 0,
    seed: null,
    rng: Math.random,
    finished: false,
    byHouse: new Map(),
    eligibleHouses: [],
    houseSelections: new Set(),
    cardSelections: new Map(),
    slotLabels: new Map(),
    currentDeck: null,
    sideboardCount: 0,
  };

  function houseName(house) {
    return HOUSE_LABELS[house] || house || 'Unknown';
  }

  function displayText(value) {
    return String(value ?? '').replace(/[\u00c6\u00e6]/g, (char) => char === 'Æ' ? 'Ae' : 'ae');
  }

  function escapeXml(value) {
    return String(value).replace(/[<>&"']/g, (char) => ({
      '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;',
    })[char]);
  }

  function placeholderSvg(card) {
    const color = HOUSE_COLORS[card.house] || '#596174';
    const title = escapeXml(displayText(card.title || 'Card'));
    const house = escapeXml(houseName(card.house));
    const type = escapeXml(card.cardType || (card.isGigantic ? 'Gigantic creature' : 'KeyForge card'));
    const lines = [];
    const words = title.split(/\s+/);
    let line = '';
    for (const word of words) {
      if ((line + ' ' + word).trim().length > 19 && line) {
        lines.push(line);
        line = word;
      } else {
        line = (line + ' ' + word).trim();
      }
    }
    if (line) lines.push(line);
    const titleSvg = lines.slice(0, 3).map((text, index) =>
      `<text x="18" y="${190 + index * 25}" fill="#f4f4f6" font-size="19" font-family="system-ui,sans-serif">${escapeXml(text)}</text>`,
    ).join('');
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 350"><rect width="250" height="350" rx="14" fill="#1a1e27"/><rect x="4" y="4" width="242" height="342" rx="12" fill="none" stroke="${color}" stroke-width="6"/><rect x="10" y="10" width="230" height="47" rx="8" fill="${color}"/><text x="20" y="40" fill="white" font-size="18" font-weight="700" font-family="system-ui,sans-serif">${house}</text><path d="M125 95l45 45-45 45-45-45z" fill="${color}" opacity=".35"/><path d="M125 110l30 30-30 30-30-30z" fill="none" stroke="#d8dbe2" stroke-width="3" opacity=".7"/>${titleSvg}<text x="18" y="300" fill="#b9c0cd" font-size="14" font-family="system-ui,sans-serif">${type}</text><text x="18" y="329" fill="#f2c65c" font-size="13" font-family="system-ui,sans-serif">LOCAL ART NOT BUNDLED</text></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }

  function setImage(image, card) {
    image.alt = `${displayText(card.title || 'Card')} — ${houseName(card.house)}`;
    image.className = 'card-art';
    image.loading = 'lazy';
    image.onerror = () => {
      image.onerror = null;
      image.src = placeholderSvg(card);
    };
    image.src = card.image || card.imageUrl || placeholderSvg(card);
  }

  function houseIconPath(house) {
    const slug = String(house || '')
      .replace(/([a-z0-9])([A-Z])/g, '$1-$2')
      .replace(/[^a-zA-Z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .toLowerCase();
    const filename = HOUSE_ICON_FILENAMES[house] || `${slug}.png`;
    return `./assets/houses/${encodeURIComponent(filename)}`;
  }

  function createCardImage(card) {
    const wrapper = document.createElement('div');
    wrapper.className = 'card-image-wrap';
    const image = document.createElement('img');
    setImage(image, card);
    wrapper.append(image);

    if (card.house) {
      const houseBadge = document.createElement('span');
      houseBadge.className = 'card-house-badge';
      houseBadge.setAttribute('aria-hidden', 'true');
      const houseIcon = document.createElement('img');
      houseIcon.alt = '';
      houseIcon.title = `${houseName(card.house)} house`;
      houseIcon.draggable = false;
      houseIcon.onerror = () => houseBadge.remove();
      houseIcon.src = houseIconPath(card.house);
      houseBadge.append(houseIcon);
      wrapper.append(houseBadge);
    }

    const pips = [];
    if (card.houseEnhancement) {
      pips.push({
        src: houseIconPath(card.houseEnhancement),
        title: `House: ${houseName(card.houseEnhancement)}`,
      });
    }
    for (const key of ENHANCEMENT_KEYS) {
      const count = Math.max(0, Number(card.enhancements?.[key] || 0));
      const label = key.slice(4);
      for (let index = 0; index < count; index += 1) {
        pips.push({
          src: `./assets/enhancements/${encodeURIComponent(label.toLowerCase())}.png`,
          title: `${label} enhancement`,
        });
      }
    }

    if (pips.length) {
      const stack = document.createElement('span');
      stack.className = 'card-enhancement-stack';
      stack.setAttribute('aria-hidden', 'true');
      const printedAmber = Math.max(0, Number(card.amber) || 0);
      stack.style.top = `${19.8 + printedAmber * 7.4}%`;
      for (const pip of pips) {
        const icon = document.createElement('img');
        icon.alt = '';
        icon.title = displayText(pip.title);
        icon.draggable = false;
        icon.onerror = () => icon.remove();
        icon.src = pip.src;
        stack.append(icon);
      }
      wrapper.append(stack);
    }
    return wrapper;
  }

  function setNotice(node, text, tone = '') {
    node.textContent = text;
    node.classList.remove('good', 'error');
    if (tone) node.classList.add(tone);
  }

  function mulberry32(seed) {
    let value = seed >>> 0;
    return () => {
      value += 0x6D2B79F5;
      let t = value;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function shuffle(items, rng) {
    for (let index = items.length - 1; index > 0; index -= 1) {
      const swapIndex = Math.floor(rng() * (index + 1));
      [items[index], items[swapIndex]] = [items[swapIndex], items[index]];
    }
    return items;
  }

  function wrapIndex(index, length) {
    return ((index % length) + length) % length;
  }

  function linkedCards(card) {
    return Array.isArray(card.linkedCards) ? card.linkedCards : [];
  }

  function deckSlots(card) {
    return (card.isGigantic ? 2 : 1) + linkedCards(card).length;
  }

  function enhancementTags(card) {
    const tags = [];
    for (const key of ENHANCEMENT_KEYS) {
      const count = Number(card.enhancements?.[key] || 0);
      if (count > 0) tags.push(`${key.slice(4)}×${count}`);
    }
    if (card.houseEnhancement) tags.push(`House: ${houseName(card.houseEnhancement)}`);
    if (card.isGigantic) tags.push('Gigantic · 2 slots');
    if (linkedCards(card).length) tags.push(`+${linkedCards(card).length} linked`);
    return tags;
  }

  function cardSummary(card) {
    return enhancementTags(card).join(' · ');
  }

  function serializedCard(card, index) {
    const record = {
      id: index + 1,
      card: card.title,
      copy_id: card.copyId,
      house: card.house,
      amber: card.amber || 0,
      enhancements: Object.fromEntries(
        ENHANCEMENT_KEYS.map((key) => [key, Number(card.enhancements?.[key] || 0)]),
      ),
    };
    if (card.houseEnhancement) record.house_enhancement = card.houseEnhancement;
    if (card.isGigantic) record.is_gigantic = true;
    if (card.rarity) record.rarity = card.rarity;
    if (linkedCards(card).length) record.linked_cards = [...linkedCards(card)];
    return record;
  }

  function downloadJson(value, filename) {
    const blob = new Blob([JSON.stringify(value, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.style.display = 'none';
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function updatePlayerOptions() {
    const maxPlayers = Math.min(10, Math.floor(state.pool.length / 60));
    for (const option of elements.players.options) {
      option.disabled = Number(option.value) > maxPlayers;
    }
    if (Number(elements.players.value) > maxPlayers) {
      elements.players.value = String(Math.max(2, Math.min(4, maxPlayers)));
    }
    return maxPlayers;
  }

  async function loadPreset(preset) {
    state.preset = preset;
    elements.start.disabled = true;
    setNotice(elements.loadStatus, `Loading the ${preset} card pool…`);
    try {
      const response = await fetch(`./data/${encodeURIComponent(preset)}.json`, { cache: 'no-store' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      state.data = await response.json();
      state.pool = (state.data.cards || []).filter((card) => !card.isToken);
      const maxPlayers = updatePlayerOptions();
      elements.start.disabled = false;
      const presetLabel = PRESET_LABELS[preset] || preset;
      setNotice(
        elements.loadStatus,
        `${presetLabel} pool ready · ${state.pool.length} draftable copies · up to ${maxPlayers} seats.`,
        'good',
      );
    } catch (error) {
      state.data = null;
      state.pool = [];
      setNotice(elements.loadStatus, `Could not load the static card bundle (${error.message}). Serve the built site over HTTP and retry.`, 'error');
    }
  }

  function getCurrentPack() {
    const direction = state.round % 2 === 0 ? 1 : -1;
    const seat = wrapIndex(state.humanIndex + state.pick * direction, state.playerCount);
    return state.packs[state.round * state.playerCount + seat];
  }

  function botScore(card, picks) {
    const stats = card.stats || {};
    let score = Number(stats.expectedAmber || 0)
      + Number(stats.amberControl || 0)
      + Number(stats.creatureControl || 0)
      + 0.5 * Number(stats.artifactControl || 0)
      + 0.5 * Number(stats.efficiency || 0)
      + 0.4 * Number(stats.recursion || 0);
    score += ENHANCEMENT_KEYS.reduce((sum, key) => sum + Number(card.enhancements?.[key] || 0), 0) * 0.7;
    if (card.houseEnhancement) score += 0.6;
    if (card.isGigantic) score += 2.5;
    if (linkedCards(card).length) score += 0.7 * linkedCards(card).length;

    const houseCounts = new Map();
    for (const pick of picks) houseCounts.set(pick.house, (houseCounts.get(pick.house) || 0) + 1);
    const topHouses = [...houseCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([house]) => house);
    if (topHouses.includes(card.house)) score += 1.2;
    score += (houseCounts.get(card.house) || 0) * 0.04;
    return score;
  }

  function chooseBotPick(pack, picks) {
    let bestIndex = 0;
    let bestScore = -Infinity;
    for (let index = 0; index < pack.length; index += 1) {
      const score = botScore(pack[index], picks) + state.rng() * 0.001;
      if (score > bestScore) {
        bestScore = score;
        bestIndex = index;
      }
    }
    return { index: bestIndex, score: bestScore };
  }

  function startDraft() {
    if (!state.pool.length) return;
    const playerCount = Number(elements.players.value);
    const needed = playerCount * 60;
    if (state.pool.length < needed) {
      setNotice(elements.loadStatus, `This preset has ${state.pool.length} draftable copies; ${playerCount} seats need ${needed}. Choose fewer players.`, 'error');
      return;
    }
    const typedSeed = elements.seed.value.trim();
    state.seed = typedSeed ? Number.parseInt(typedSeed, 10) : Math.floor(Math.random() * 0xFFFFFFFF);
    if (!Number.isFinite(state.seed)) state.seed = Math.floor(Math.random() * 0xFFFFFFFF);
    state.rng = mulberry32(state.seed);
    state.playerCount = playerCount;
    state.players = Array.from({ length: playerCount }, () => []);
    state.botLogs = Array.from({ length: playerCount }, () => []);
    state.packs = Array.from({ length: playerCount * 6 }, () => []);
    state.round = 0;
    state.pick = 0;
    state.humanIndex = 0;
    state.finished = false;
    state.byHouse = new Map();
    state.eligibleHouses = [];
    state.houseSelections = new Set();
    state.cardSelections = new Map();
    state.slotLabels = new Map();
    state.currentDeck = null;
    state.sideboardCount = 0;

    const shuffled = shuffle([...state.pool], state.rng);
    for (let packIndex = 0; packIndex < state.packs.length; packIndex += 1) {
      state.packs[packIndex] = shuffled.splice(0, 10);
    }
    elements.draftExports.hidden = true;
    elements.packEmpty.hidden = true;
    elements.openDeckbuilder.disabled = true;
    elements.pickTotal.textContent = `0 / 60`;
    renderPickSummary();
    renderPack();
    setNotice(elements.loadStatus, `Draft started · ${state.preset} preset · seed ${state.seed}. Your picks and exports stay in memory unless you download a file.`, 'good');
  }

  function renderPack() {
    elements.packGrid.replaceChildren();
    if (state.finished) {
      elements.packTitle.textContent = 'Draft complete';
      elements.packCount.textContent = 'Complete';
      elements.draftProgress.textContent = `All six rounds complete · seed ${state.seed}`;
      elements.packEmpty.hidden = false;
      elements.packEmpty.querySelector('p').textContent = 'Your card pool is ready. Open the deckbuilder to compare houses or download the files you want.';
      return;
    }
    const pack = getCurrentPack();
    if (!pack || !pack.length) {
      finishDraft();
      return;
    }
    elements.packEmpty.hidden = true;
    elements.packTitle.textContent = `Round ${state.round + 1} · Pick ${state.pick + 1}`;
    elements.packCount.textContent = `${pack.length} cards`;
    elements.draftProgress.textContent = `Round ${state.round + 1} of 6 · Pick ${state.pick + 1} of 10 · ${state.playerCount} seats`;

    for (let index = 0; index < pack.length; index += 1) {
      const card = pack[index];
      const tile = document.createElement('article');
      tile.className = 'card-tile';
      const button = document.createElement('button');
      button.type = 'button';
      const companions = linkedCards(card);
      const companionLabel = companions.length
        ? `; brings linked cards: ${companions.map(displayText).join(', ')}`
        : '';
      button.setAttribute(
        'aria-label',
        `Pick ${displayText(card.title)}, ${houseName(card.house)}${companionLabel}`,
      );
      button.addEventListener('click', () => pickCard(index));
      attachCardPreview(button, card);
      const image = createCardImage(card);
      const meta = document.createElement('span');
      meta.className = 'card-meta';
      const title = document.createElement('strong');
      title.textContent = displayText(card.title);
      const details = document.createElement('small');
      details.textContent = [houseName(card.house), cardSummary(card)].filter(Boolean).join(' · ');
      meta.append(title, details);
      button.append(image, meta);
      tile.append(button);
      elements.packGrid.append(tile);
    }
  }

  function pickCard(index) {
    if (state.finished) return;
    hidePreview();
    const pack = getCurrentPack();
    if (!pack || !pack[index]) return;
    const [picked] = pack.splice(index, 1);
    state.players[0].push(picked);

    const direction = state.round % 2 === 0 ? 1 : -1;
    const base = state.round * state.playerCount;
    for (let seat = 1; seat < state.playerCount; seat += 1) {
      const packIndex = base + wrapIndex(seat + state.pick * direction, state.playerCount);
      const botPack = state.packs[packIndex];
      if (!botPack || !botPack.length) continue;
      const choice = chooseBotPick(botPack, state.players[seat]);
      const [botCard] = botPack.splice(choice.index, 1);
      state.players[seat].push(botCard);
      state.botLogs[seat].push({
        pick: state.round * 10 + state.pick + 1,
        card: serializedCard(botCard, state.botLogs[seat].length),
        score: Number(choice.score.toFixed(3)),
      });
    }

    state.pick += 1;
    if (state.pick >= 10) {
      state.round += 1;
      state.pick = 0;
    }
    renderPickSummary();
    elements.openDeckbuilder.disabled = state.players[0].length === 0;
    if (state.round >= 6) finishDraft();
    else renderPack();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  }

  function finishDraft() {
    state.finished = true;
    elements.draftExports.hidden = false;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.packEmpty.querySelector('p').textContent = 'Your card pool is ready. Open the deckbuilder to compare houses or download the files you want.';
    elements.packTitle.textContent = 'Draft complete';
    elements.packCount.textContent = 'Complete';
    elements.draftProgress.textContent = `All six rounds complete · seed ${state.seed}`;
    elements.openDeckbuilder.disabled = state.players[0].length === 0;
    setNotice(elements.loadStatus, 'Draft complete. Nothing has been saved; choose a download button if you want a local file.', 'good');
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  }

  function renderPickSummary() {
    const picks = state.players[0] || [];
    elements.pickTotal.textContent = `${picks.length} / 60`;
    elements.picks.replaceChildren();
    if (!picks.length) {
      elements.picks.className = 'pick-summary empty-copy';
      elements.picks.textContent = 'Your drafted cards will appear here, grouped by house.';
      return;
    }
    elements.picks.className = 'pick-summary';
    const grouped = new Map();
    for (const card of picks) {
      if (!grouped.has(card.house)) grouped.set(card.house, []);
      grouped.get(card.house).push(card);
    }
    const sorted = [...grouped.entries()].sort((a, b) => b[1].length - a[1].length || houseName(a[0]).localeCompare(houseName(b[0])));
    for (const [house, cards] of sorted) {
      const section = document.createElement('section');
      section.className = 'pick-house';
      const heading = document.createElement('h4');
      const name = document.createElement('span');
      name.textContent = houseName(house);
      const count = document.createElement('span');
      count.textContent = `${cards.length} picks · ${cards.reduce((sum, card) => sum + deckSlots(card), 0)} slots`;
      heading.append(name, count);
      const list = document.createElement('ul');
      for (const card of cards) {
        const row = document.createElement('li');
        const title = document.createElement('span');
        title.className = 'pick-card-name';
        title.tabIndex = 0;
        title.textContent = displayText(card.title);
        attachCardPreview(title, card);
        const tags = document.createElement('span');
        tags.textContent = card.isGigantic ? '2 slots' : (linkedCards(card).length ? `+${linkedCards(card).length}` : '');
        row.append(title, tags);
        list.append(row);
      }
      section.append(heading, list);
      elements.picks.append(section);
    }
  }

  function exportDraft() {
    const result = {};
    state.players.forEach((picks, index) => {
      result[`Player ${index + 1}`] = picks.map((card, cardIndex) => serializedCard(card, cardIndex));
    });
    result._meta = { preset: state.preset, seed: state.seed, players: state.playerCount, rounds: 6 };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-draft-${stamp}.json`);
  }

  function exportBotPicks() {
    const result = {
      preset: state.preset,
      seed: state.seed,
      players: state.botLogs.slice(1).map((picks, index) => ({
        player: `Player ${index + 2}`,
        picks,
      })),
    };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-bot-picks-${stamp}.json`);
  }

  function buildHouseMap() {
    const byHouse = new Map();
    for (const card of state.players[0] || []) {
      if (!TOKEN_NAMES[card.house]) continue;
      if (!byHouse.has(card.house)) byHouse.set(card.house, []);
      byHouse.get(card.house).push(card);
    }
    return byHouse;
  }

  function defaultCardSelection(cards) {
    const chosen = new Set();
    const reservedCompanions = new Set();
    let slots = 0;
    for (const card of cards) {
      if (reservedCompanions.has(card.title)) continue;
      const count = deckSlots(card);
      if (slots + count > 12) continue;
      chosen.add(card.copyId);
      slots += count;
      for (const companion of linkedCards(card)) reservedCompanions.add(companion);
    }
    return chosen;
  }

  function ensureDeckSelections() {
    state.byHouse = buildHouseMap();
    state.eligibleHouses = [...state.byHouse.entries()]
      .filter(([, cards]) => cards.reduce((sum, card) => sum + deckSlots(card), 0) >= 6)
      .sort((a, b) => b[1].reduce((sum, card) => sum + deckSlots(card), 0) - a[1].reduce((sum, card) => sum + deckSlots(card), 0))
      .map(([house]) => house);

    for (const house of state.eligibleHouses) {
      if (!state.cardSelections.has(house)) {
        state.cardSelections.set(house, defaultCardSelection(state.byHouse.get(house)));
      }
    }
    const eligibleSet = new Set(state.eligibleHouses);
    state.houseSelections = new Set([...state.houseSelections].filter((house) => eligibleSet.has(house)));
    if (state.houseSelections.size === 0 && state.eligibleHouses.length >= 3) {
      state.houseSelections = new Set(state.eligibleHouses.slice(0, 3));
    }
  }

  function renderDeckbuilder() {
    const picks = state.players[0] || [];
    if (!picks.length) {
      elements.houseChoices.textContent = 'Complete a draft to populate house pools.';
      elements.houseChoices.className = 'house-choices empty-copy';
      elements.comparisonBoard.replaceChildren();
      elements.deckStatus.textContent = 'Your drafted cards will appear here after a draft.';
      elements.downloadDeck.disabled = true;
      elements.houseCount.textContent = 'Select exactly three houses to export a deck.';
      return;
    }

    ensureDeckSelections();
    elements.houseChoices.replaceChildren();
    elements.houseChoices.className = 'house-choices';
    elements.comparisonBoard.replaceChildren();
    state.slotLabels = new Map();

    for (const house of state.eligibleHouses) {
      const choice = document.createElement('label');
      choice.className = 'house-choice';
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = state.houseSelections.has(house);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) state.houseSelections.add(house);
        else state.houseSelections.delete(house);
        renderDeckbuilder();
      });
      const label = document.createElement('strong');
      label.textContent = houseName(house);
      const totalSlots = state.byHouse.get(house).reduce((sum, card) => sum + deckSlots(card), 0);
      const small = document.createElement('small');
      small.textContent = `${state.byHouse.get(house).length} cards · ${totalSlots} slots`;
      choice.append(checkbox, label, small);
      elements.houseChoices.append(choice);
    }

    const activeHouses = state.eligibleHouses.filter((house) => state.houseSelections.has(house));
    elements.houseCount.textContent = `${activeHouses.length} house${activeHouses.length === 1 ? '' : 's'} selected · exactly 3 required for export`;

    for (const house of activeHouses) {
      const cards = state.byHouse.get(house);
      const selected = state.cardSelections.get(house) || new Set();
      const column = document.createElement('section');
      column.className = 'house-column';
      const header = document.createElement('header');
      const title = document.createElement('h3');
      title.textContent = `${houseName(house)} · ${cards.length} drafted`;
      const slotLabel = document.createElement('p');
      slotLabel.className = 'house-slot-status';
      state.slotLabels.set(house, slotLabel);
      header.append(title, slotLabel);
      const list = document.createElement('div');
      list.className = 'house-card-list';

      for (const card of cards) {
        const row = document.createElement('div');
        row.className = 'deck-card-row';
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = selected.has(card.copyId);
        checkbox.setAttribute('aria-label', `Select ${displayText(card.title)}`);
        checkbox.addEventListener('change', () => {
          if (checkbox.checked) selected.add(card.copyId);
          else selected.delete(card.copyId);
          state.cardSelections.set(house, selected);
          updateDeckStatus();
        });
        const name = document.createElement('span');
        name.className = 'card-name';
        name.tabIndex = 0;
        name.textContent = displayText(card.title);
        attachCardPreview(name, card);
        const tags = document.createElement('span');
        tags.className = 'card-tags';
        tags.textContent = enhancementTags(card).join(' · ');
        row.append(checkbox, name, tags);
        list.append(row);
      }
      column.append(header, list);
      elements.comparisonBoard.append(column);
    }

    updateDeckStatus();
  }

  function computeDeck(chosen) {
    const houses = Object.keys(chosen);
    if (houses.length !== 3) throw new Error('A deck must contain exactly three houses.');
    const deck = [];
    const seenCopyIds = new Set();
    const tokensPerHouse = {};
    let giganticCount = 0;
    let linkedAdded = 0;

    for (const house of houses) {
      if (!TOKEN_NAMES[house]) throw new Error(`No filler token is configured for ${house}.`);
      const entries = [];
      const linkedCompanions = new Set();
      const selectedTitles = new Set();

      for (const card of chosen[house]) {
        if (!card || !card.copyId) throw new Error('A selected card is missing its copy ID.');
        if (seenCopyIds.has(card.copyId)) throw new Error(`Card copy selected more than once: ${card.copyId}`);
        seenCopyIds.add(card.copyId);
        if (card.house !== house) throw new Error(`${card.title} does not belong to ${house}.`);
        if (linkedCompanions.has(card.title)) {
          throw new Error(`Linked companion “${card.title}” is already included by its trigger.`);
        }
        selectedTitles.add(card.title);

        if (card.isGigantic) {
          giganticCount += 1;
          const base = serializedCard(card, deck.length + entries.length);
          entries.push({
            ...base,
            card: `${card.title} (Top Half)`,
            gigantic_title: card.title,
            is_gigantic: true,
            is_gigantic_half: true,
            half: 'top',
          });
          entries.push({
            id: deck.length + entries.length + 2,
            card: `${card.title} (Bottom Half)`,
            gigantic_title: card.title,
            copy_id: `${card.copyId}:bottom`,
            house,
            amber: 0,
            enhancements: {},
            is_gigantic: true,
            is_gigantic_half: true,
            half: 'bottom',
          });
        } else {
          entries.push(serializedCard(card, deck.length + entries.length));
        }

        for (const [companionIndex, companion] of linkedCards(card).entries()) {
          if (selectedTitles.has(companion)) {
            throw new Error(`Linked companion “${companion}” was also selected manually in ${house}.`);
          }
          if (linkedCompanions.has(companion)) {
            throw new Error(`Linked companion “${companion}” would be added more than once.`);
          }
          linkedCompanions.add(companion);
          linkedAdded += 1;
          entries.push({
            id: deck.length + entries.length + 1,
            card: companion,
            house,
            copy_id: `linked:${card.copyId}:${companionIndex + 1}`,
            amber: 0,
            enhancements: {},
            is_linked: true,
            linked_from: card.copyId,
          });
        }
      }

      const slots = entries.length;
      if (slots < 6 || slots > 12) {
        throw new Error(`${house} must contribute 6–12 effective card slots; selected ${slots}.`);
      }
      for (const entry of entries) {
        entry.id = deck.length + 1;
        deck.push(entry);
      }
      const tokenCount = 12 - slots;
      tokensPerHouse[house] = tokenCount;
      for (let index = 0; index < tokenCount; index += 1) {
        deck.push({
          id: deck.length + 1,
          card: TOKEN_NAMES[house],
          house,
          copy_id: `token:${house}:${index + 1}`,
          amber: 0,
          enhancements: {},
          is_token: true,
        });
      }
    }

    if (deck.length !== 36) throw new Error(`Internal deck error: expected 36 cards, got ${deck.length}.`);
    return {
      houses,
      cards: deck,
      tokens_per_house: tokensPerHouse,
      gigantic_count: giganticCount,
      linked_cards_added: linkedAdded,
    };
  }

  function updateDeckStatus() {
    const activeHouses = state.eligibleHouses.filter((house) => state.houseSelections.has(house));
    const chosen = {};
    let allSlotsValid = true;

    for (const house of activeHouses) {
      const selectedIds = state.cardSelections.get(house) || new Set();
      const selectedCards = (state.byHouse.get(house) || []).filter((card) => selectedIds.has(card.copyId));
      chosen[house] = selectedCards;
      const slots = selectedCards.reduce((sum, card) => sum + deckSlots(card), 0);
      const valid = slots >= 6 && slots <= 12;
      allSlotsValid = allSlotsValid && valid;
      const label = state.slotLabels.get(house);
      if (label) {
        const tokenCount = Math.max(0, 12 - slots);
        label.textContent = valid
          ? `${slots}/12 slots · +${tokenCount} ${TOKEN_NAMES[house]} tokens`
          : `${slots}/12 slots · choose 6–12`;
        label.classList.toggle('invalid', !valid);
      }
    }

    state.currentDeck = null;
    elements.downloadDeck.disabled = true;
    if (activeHouses.length !== 3) {
      const message = activeHouses.length > 3
        ? `${activeHouses.length} house pools are visible for comparison. Select exactly three to validate and export.`
        : `Select exactly three houses (${activeHouses.length} selected). House columns remain visible for comparison.`;
      setNotice(elements.deckStatus, message);
      return;
    }
    if (!allSlotsValid) {
      setNotice(elements.deckStatus, 'Each selected house needs 6–12 effective slots before export.', 'error');
      return;
    }
    try {
      const deck = computeDeck(chosen);
      state.currentDeck = deck;
      state.sideboardCount = (state.players[0] || []).length - Object.values(chosen).reduce((sum, cards) => sum + cards.length, 0);
      elements.downloadDeck.disabled = false;
      setNotice(elements.deckStatus, 'Legal 36-card deck ready. The file will download only when you click the button.', 'good');
    } catch (error) {
      setNotice(elements.deckStatus, error.message, 'error');
    }
  }

  function exportDeck() {
    if (!state.currentDeck) return;
    const filename = `cubeforge-deck-${state.preset}-${new Date().toISOString().slice(0, 10)}.json`;
    downloadJson({ ...state.currentDeck, sideboard_count: state.sideboardCount }, filename);
  }

  function attachCardPreview(node, card) {
    node.addEventListener('mouseenter', (event) => showPreview(card, event));
    node.addEventListener('mousemove', positionPreview);
    node.addEventListener('mouseleave', hidePreview);
    node.addEventListener('focus', (event) => showPreview(card, event));
    node.addEventListener('blur', hidePreview);
  }

  function showPreview(card, event) {
    elements.previewImageWrap.replaceChildren(createCardImage(card));
    elements.previewCaption.textContent = displayText(`${card.title} · ${houseName(card.house)}`);
    elements.previewLinkedList.replaceChildren();
    const companions = linkedCards(card);
    elements.previewLinked.hidden = companions.length === 0;
    for (const companion of companions) {
      const item = document.createElement('li');
      item.textContent = displayText(companion);
      elements.previewLinkedList.append(item);
    }
    elements.preview.hidden = false;
    elements.preview.setAttribute('aria-hidden', 'false');
    positionPreview(event);
  }

  function positionPreview(event) {
    if (elements.preview.hidden) return;
    const x = Number.isFinite(event?.clientX) && event.clientX > 0 ? event.clientX : 18;
    const y = Number.isFinite(event?.clientY) && event.clientY > 0 ? event.clientY : 42;
    const width = elements.preview.offsetWidth || 208;
    const height = elements.preview.offsetHeight || 320;
    const maxLeft = Math.max(8, window.innerWidth - width - 8);
    const maxTop = Math.max(8, window.innerHeight - height - 8);
    const preferredLeft = x + width + 18 > window.innerWidth - 8 ? x - width - 14 : x + 14;
    const preferredTop = y + height + 12 > window.innerHeight - 8 ? y - height - 12 : y + 12;
    elements.preview.style.left = `${Math.max(8, Math.min(preferredLeft, maxLeft))}px`;
    elements.preview.style.top = `${Math.max(8, Math.min(preferredTop, maxTop))}px`;
  }

  function hidePreview() {
    elements.preview.hidden = true;
    elements.preview.setAttribute('aria-hidden', 'true');
  }

  function switchTab(viewId) {
    document.querySelectorAll('.tab').forEach((tab) => {
      const active = tab.dataset.tab === viewId;
      tab.classList.toggle('active', active);
      tab.setAttribute('aria-selected', String(active));
    });
    document.querySelectorAll('.workflow-view').forEach((view) => {
      view.classList.toggle('active', view.id === viewId);
    });
    hidePreview();
    if (viewId === 'deck-view') renderDeckbuilder();
  }

  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });
  elements.start.addEventListener('click', startDraft);
  elements.openDeckbuilder.addEventListener('click', () => switchTab('deck-view'));
  elements.downloadDraft.addEventListener('click', exportDraft);
  elements.downloadBotPicks.addEventListener('click', exportBotPicks);
  elements.downloadDeck.addEventListener('click', exportDeck);
  elements.preset.addEventListener('change', async () => {
    if (state.players[0]?.length && !window.confirm('Change preset and discard the in-memory draft?')) {
      elements.preset.value = state.preset;
      return;
    }
    state.players = [];
    state.finished = false;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.draftExports.hidden = true;
    renderPickSummary();
    elements.pickTotal.textContent = '0 / 60';
    elements.openDeckbuilder.disabled = true;
    renderDeckbuilder();
    await loadPreset(elements.preset.value);
  });

  loadPreset(state.preset);
})();
