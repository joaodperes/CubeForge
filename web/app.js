(() => {
  'use strict';

  const HOUSE_LABELS = { StarAlliance: 'Star Alliance', IronyxRebels: 'Ironyx Rebels', Elders: 'Mars Elders' };
  const HOUSE_ICON_FILENAMES = { StarAlliance: 'star-alliance.png', IronyxRebels: 'rebels.png', Elders: 'mars.png' };
  const HOUSE_COLORS = {
    Brobnar: '#c63826', Dis: '#782c8a', Logos: '#2a7dc2', Mars: '#58a848',
    Sanctum: '#2c6cb0', Shadows: '#484c56', Untamed: '#36803e',
    Saurian: '#ba8a24', StarAlliance: '#269aa8', Unfathomable: '#204c7a',
    Ekwidon: '#a85c2a', Geistoid: '#5c766e', Skyborn: '#6092cc',
    IronyxRebels: '#8a5634', Redemption: '#a4344a', Ouboros: '#7e3496',
  };
  const ENHANCEMENT_KEYS = [
    'Enh.Amber', 'Enh.Capture', 'Enh.Draw', 'Enh.Damage', 'Enh.Discard', 'Enh.Power',
  ];
  const HOUSE_ENHANCEMENT_KEY = 'Enh.House';
  const $ = (selector) => document.querySelector(selector);
  const elements = {
    loadStatus: $('#load-status'),
    preset: $('#preset-select'),
    ruleset: $('#ruleset-select'),
    packSize: $('#pack-size-input'),
    packSizeField: $('#pack-size-field'),
    numPacks: $('#num-packs-input'),
    numPacksField: $('#num-packs-field'),
    fillTokensToggle: $('#fill-tokens-toggle'),
    fillTokensField: $('#fill-tokens-field'),
    players: $('#players-select'),
    seed: $('#seed-input'),
    assignmentModeField: $('#assignment-mode-field'),
    asDesignedToggle: $('#as-designed-toggle'),
    start: $('#start-draft'),
    infoDraftHeading: $('#info-draft-heading'),
    infoDraftShape: $('#info-draft-shape'),
    infoStatRounds: $('#info-stat-rounds'),
    infoStatPackSize: $('#info-stat-pack-size'),
    infoStatPicks: $('#info-stat-picks'),
    infoRulesetNote: $('#info-ruleset-note'),
    deckExportExplainer: $('#deck-export-explainer'),
    deckTab: $('#deckbuilder-tab'),
    contentsSummary: $('#contents-summary'),
    contentsPresetTitle: $('#contents-preset-title'),
    contentsDescription: $('#contents-description'),
    contentsSearch: $('#contents-search'),
    contentsCount: $('#contents-count'),
    contentsList: $('#cube-contents-list'),
    draftProgress: $('#draft-progress'),
    draftSeedFootnote: $('#draft-seed-footnote'),
    linkedPackagesBody: $('#linked-packages-body'),
    fillerTokensBody: $('#filler-tokens-body'),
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
    generateArchonCard: $('#generate-archon-card'),
    downloadDeck: $('#download-deck'),
    preview: $('#card-preview'),
    previewImageWrap: $('#preview-image-wrap'),
    previewCaption: $('#preview-caption'),
    previewLinked: $('#preview-linked'),
    previewLinkedList: $('#preview-linked-list'),
  };

  const FALLBACK_RULESET = {
    name: 'classic',
    displayName: 'Classic (6 packs × 10)',
    description: '',
    numPacks: 6,
    packSize: 10,
    maxPlayers: null,
    fillPodWithTokens: true,
  };

  const state = {
    data: null,
    preset: '',
    presetCatalog: new Map(),
    rulesetCatalog: new Map(),
    ruleset: FALLBACK_RULESET.name,
    packSize: FALLBACK_RULESET.packSize,
    numPacks: FALLBACK_RULESET.numPacks,
    fillTokens: FALLBACK_RULESET.fillPodWithTokens,
    rulesetMaxPlayers: FALLBACK_RULESET.maxPlayers,
    tokenNames: {},
    linkedPackages: [],
    fillerTokens: [],
    giganticSupportPool: [],
    pool: [],
    asDesignedAvailable: false,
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

  function picksPerPlayer() {
    return state.packSize * state.numPacks;
  }

  function clampDraftInt(value, fallback, min, max) {
    const parsed = Number.parseInt(value, 10);
    if (!Number.isFinite(parsed)) return fallback;
    return Math.min(max, Math.max(min, parsed));
  }

  function syncShapeFromInputs() {
    state.packSize = clampDraftInt(elements.packSize.value, state.packSize, 1, 20);
    state.numPacks = clampDraftInt(elements.numPacks.value, state.numPacks, 1, 12);
    state.fillTokens = Boolean(elements.fillTokensToggle.checked);
  }

  function setShapeFieldsVisible(visible) {
    // The pack inputs belong to the "Custom" ruleset; stored rulesets apply silently.
    elements.packSizeField.hidden = !visible;
    elements.numPacksField.hidden = !visible;
    elements.fillTokensField.hidden = !visible;
  }

  function applyRulesetToInputs(ruleset, { keepShape = false } = {}) {
    state.ruleset = ruleset.name;
    state.rulesetMaxPlayers = ruleset.maxPlayers ?? null;
    if (!keepShape) {
      elements.packSize.value = String(ruleset.packSize);
      elements.numPacks.value = String(ruleset.numPacks);
      elements.fillTokensToggle.checked = Boolean(ruleset.fillPodWithTokens);
    }
    syncShapeFromInputs();
    setShapeFieldsVisible(ruleset.name === 'custom');
  }

  function setShapeControlsDisabled(disabled) {
    elements.ruleset.disabled = disabled;
    elements.packSize.disabled = disabled;
    elements.numPacks.disabled = disabled;
    elements.fillTokensToggle.disabled = disabled;
  }

  function updateRulesetDisplays() {
    const total = picksPerPlayer();
    const rulesetEntry = state.rulesetCatalog.get(state.ruleset);
    const rulesetLabel = rulesetEntry?.displayName || state.ruleset;
    if (elements.infoDraftHeading) {
      elements.infoDraftHeading.textContent = `${state.numPacks} rounds, ${total} picks`;
    }
    if (elements.infoDraftShape) {
      elements.infoDraftShape.textContent = `Each seat starts with ${state.numPacks} packs of ${state.packSize} cards.`;
    }
    if (elements.infoStatRounds) elements.infoStatRounds.textContent = String(state.numPacks);
    if (elements.infoStatPackSize) elements.infoStatPackSize.textContent = String(state.packSize);
    if (elements.infoStatPicks) elements.infoStatPicks.textContent = String(total);
    if (elements.infoRulesetNote) {
      const seatCap = state.rulesetMaxPlayers == null
        ? 'the cube size dictates the maximum number of players'
        : `the ${rulesetLabel} ruleset caps seats at ${state.rulesetMaxPlayers}`;
      const filler = state.fillTokens
        ? 'Exported decks are filled to 36 cards with house tokens.'
        : 'Exported decks use drafted slots only (token filler off).';
      elements.infoRulesetNote.textContent =
        `Pack structure follows the selected draft ruleset (currently ${rulesetLabel}: `
        + `${state.numPacks} packs × ${state.packSize} cards, ${total} picks per player); ${seatCap}. ${filler}`;
    }
    if (elements.deckExportExplainer) {
      elements.deckExportExplainer.textContent = state.fillTokens
        ? 'Cards marked oversized in metadata use two deck slots. Linked companions are added with their trigger. House tokens fill each selected house to twelve.'
        : 'Cards marked oversized in metadata use two deck slots. Linked companions are added with their trigger. Token filler is off for this ruleset, so exported decks use drafted slots only.';
    }
    if (!state.players[0]?.length) {
      elements.pickTotal.textContent = `0 / ${total}`;
    }
    updatePlayerOptions();
  }

  function houseName(house) {
    return HOUSE_LABELS[house] || house || 'Unknown';
  }

  function canonicalText(value) {
    return String(value ?? '');
  }

  function displayText(value) {
    // Display-only fallback: keep source titles intact in image paths and saved data.
    return canonicalText(value).replace(/[\u00c6\u00e6]/g, 'ae');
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

  function cardNeedsHouseBadge(card) {
    if (card.alwaysShowHouseBadge && card.house) return true;
    const flexible = Boolean(
      card.isMaverick
      || card.is_maverick
      || card.maverick
      || card.maverickHouse
      || card.isGeneric
      || card.is_generic
      || (Array.isArray(card.houseOptions) && card.houseOptions.length !== 1),
    );
    // If the card art already belongs to its assigned house, don't duplicate that
    // house mark as though it were an enhancement. Otherwise mark the assigned house.
    if (card.imageHouse && card.house && card.imageHouse === card.house) return false;
    return flexible;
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

    if (card.house && cardNeedsHouseBadge(card)) {
      // Keyteki-style house corner: a house-colored triangle at the top-left
      // corner with the sigil over it (keyteki draws its maverick-<house>
      // corner piece the same way — never a full-card border).
      const corner = document.createElement('span');
      corner.className = 'card-house-corner';
      corner.setAttribute('aria-hidden', 'true');
      corner.style.setProperty('--house-color', HOUSE_COLORS[card.house] || '#596174');
      wrapper.append(corner);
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
      // Mirror Keyteki's 300x420 anchors, with the 32px source pips scaled to 28px.
      const stack = document.createElement('span');
      stack.className = 'card-enhancement-stack';
      stack.setAttribute('aria-hidden', 'true');
      stack.dataset.enhancementCount = String(pips.length);
      const printedAmber = Math.max(0, Number(card.amber) || 0);
      const base = document.createElement('img');
      base.className = 'card-enhancement-base';
      base.alt = '';
      base.draggable = false;
      base.style.top = `${((59 + printedAmber * 30) / 420) * 100}%`;
      base.onerror = () => base.remove();
      base.src = `./assets/enhancements/base-${Math.min(pips.length, 5)}.png`;
      stack.append(base);
      const pipPitch = 31 * (28 / 32);
      for (const [index, pip] of pips.entries()) {
        const icon = document.createElement('img');
        icon.className = 'card-enhancement-pip';
        icon.alt = '';
        icon.title = displayText(pip.title);
        icon.draggable = false;
        icon.style.top = `${((69 + printedAmber * 30 + index * pipPitch) / 420) * 100}%`;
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

  function copyCard(card) {
    return {
      ...card,
      linkedCards: [...linkedCards(card)],
      enhancements: Object.fromEntries(
        ENHANCEMENT_KEYS.map((key) => [key, Number(card.enhancements?.[key] || 0)]),
      ),
      houseEnhancement: String(card.houseEnhancement || ''),
    };
  }

  function assignHouses(pool, houses, rng) {
    const cards = pool.map((card) => ({
      ...copyCard(card),
      enhancements: Object.fromEntries(ENHANCEMENT_KEYS.map((key) => [key, 0])),
      houseEnhancement: '',
    }));
    const activeHouses = Array.isArray(houses) && houses.length
      ? [...houses]
      : [...new Set(cards.map((card) => card.house).filter(Boolean))];
    const loads = new Map(activeHouses.map((house) => [house, 0]));
    const optionsByIndex = cards.map((card) => {
      const declared = Array.isArray(card.assignmentHouses) && card.assignmentHouses.length
        ? card.assignmentHouses
        : (Array.isArray(card.houseOptions) ? card.houseOptions : []);
      const eligible = declared.filter((house) => activeHouses.includes(house));
      return eligible.length ? eligible : [card.house].filter(Boolean);
    });
    const flexible = [];
    cards.forEach((card, index) => {
      const options = optionsByIndex[index];
      if (options.length === 1) {
        card.house = options[0];
        loads.set(card.house, (loads.get(card.house) || 0) + 1);
      } else if (options.length > 1) {
        flexible.push({ index, options });
      }
    });
    flexible.sort((left, right) => left.options.length - right.options.length || left.index - right.index);
    for (const { index, options } of flexible) {
      const least = Math.min(...options.map((house) => loads.get(house) || 0));
      const tied = options.filter((house) => (loads.get(house) || 0) === least);
      const selectedHouse = tied[Math.floor(rng() * tied.length)];
      cards[index].house = selectedHouse;
      loads.set(selectedHouse, (loads.get(selectedHouse) || 0) + 1);
    }
    for (const card of cards) {
      const variant = card.imageVariants?.[card.house];
      if (variant) {
        card.image = variant.image || '';
        card.imageUrl = variant.imageUrl || '';
        card.imageHouse = variant.imageHouse || card.house;
      }
    }
    return cards;
  }

  function assignHouseEnhancements(pool, rate, houses, rng) {
    const cards = pool.map((card) => ({ ...copyCard(card), houseEnhancement: '' }));
    const nonTokens = cards.filter((card) => !card.isToken);
    const value = Math.max(0, Number(rate || 0));
    const target = value >= 1
      ? Math.round(value)
      : (value > 0 && nonTokens.length ? Math.max(1, Math.round(nonTokens.length * value)) : 0);
    const activeHouses = Array.isArray(houses) && houses.length
      ? houses : [...new Set(cards.map((card) => card.house).filter(Boolean))];
    if (activeHouses.length < 2) return cards;

    for (let index = 0; index < target; index += 1) {
      const eligible = cards.filter((card) => {
        if (card.isToken || card.houseEnhancement) return false;
        const pipCount = ENHANCEMENT_KEYS.reduce(
          (sum, key) => sum + Number(card.enhancements?.[key] || 0),
          0,
        );
        const capacity = Math.max(0, 5 - Number(card.amber || 0));
        return pipCount < capacity && activeHouses.some((house) => house !== card.house);
      });
      if (!eligible.length) break;
      const selected = eligible[Math.floor(rng() * eligible.length)];
      const targets = activeHouses.filter((house) => house !== selected.house);
      if (!targets.length) continue;
      selected.houseEnhancement = targets[Math.floor(rng() * targets.length)];
    }
    return cards;
  }

  function assignEnhancements(pool, inventory, rng) {
    const cards = pool.map((card) => ({
      ...copyCard(card),
      enhancements: Object.fromEntries(ENHANCEMENT_KEYS.map((key) => [key, 0])),
    }));
    for (const key of ENHANCEMENT_KEYS) {
      const total = Math.max(0, Number(inventory?.[key] || 0));
      for (let index = 0; index < total; index += 1) {
        const eligible = cards.filter((card) => {
          if (card.isToken) return false;
          const assigned = ENHANCEMENT_KEYS.reduce(
            (sum, enhancement) => sum + Number(card.enhancements[enhancement] || 0),
            0,
          ) + (card.houseEnhancement ? 1 : 0);
          const capacity = Math.max(0, 5 - Number(card.amber || 0));
          return assigned < capacity
            && (key !== 'Enh.Power' || String(card.cardType || '').toLowerCase() === 'creature');
        });
        if (!eligible.length) break;
        const selected = eligible[Math.floor(rng() * eligible.length)];
        selected.enhancements[key] += 1;
      }
    }
    return cards;
  }

  function wrapIndex(index, length) {
    return ((index % length) + length) % length;
  }

  function linkedCards(card) {
    return Array.isArray(card.linkedCards) ? card.linkedCards : [];
  }

  function nonSelfLinkedCards(card) {
    return linkedCards(card).filter((title) => title !== card.title);
  }

  function assignGiganticSupports(pool, supportPool, rng) {
    const supports = Array.isArray(supportPool) ? supportPool.filter(Boolean) : [];
    if (!supports.length) return [...pool];
    const supportTitles = new Set(supports);
    return pool.map((card) => {
      if (!card.isGigantic) return card;
      const existing = linkedCards(card).filter((title) => !supportTitles.has(title));
      const selected = supports[Math.floor(rng() * supports.length)];
      return { ...card, linkedCards: [...existing, selected] };
    });
  }

  function linkedCardPreview(title, trigger) {
    const detail = state.data?.linkedCardDetails?.[title] || {};
    return {
      title,
      house: trigger.house,
      imageHouse: detail.imageHouse || detail.house || '',
      houseOptions: detail.houseOptions || [],
      cardType: detail.cardType || 'Linked card',
      image: detail.image || '',
      imageUrl: detail.imageUrl || '',
      amber: Number(detail.amber || 0),
      enhancements: detail.enhancements || {},
      isGigantic: Boolean(detail.isGigantic),
      isGeneric: Boolean(detail.isGeneric),
      alwaysShowHouseBadge: Boolean(detail.alwaysShowHouseBadge),
      linkedCards: [],
    };
  }

  function deckSlots(card) {
    return (card.isGigantic ? 2 : 1) + linkedCards(card).length;
  }

  function enhancementTags(card) {
    const tags = [];
    if (card.houseEnhancement) tags.push(`House: ${houseName(card.houseEnhancement)}`);
    for (const key of ENHANCEMENT_KEYS) {
      const count = Number(card.enhancements?.[key] || 0);
      if (count > 0) tags.push(`${key.slice(4)}×${count}`);
    }
    if (card.isGigantic) tags.push('Oversized · 2 slots');
    if (linkedCards(card).length) tags.push(`+${linkedCards(card).length} linked`);
    return tags;
  }

  function cardSummary(card) {
    return enhancementTags(card).join(' · ');
  }

  function serializedCard(card, index) {
    const record = {
      id: index + 1,
      card: canonicalText(card.title),
      copy_id: card.copyId,
      house: card.house,
      amber: card.amber || 0,
      enhancements: Object.fromEntries(
        ENHANCEMENT_KEYS.map((key) => [key, Number(card.enhancements?.[key] || 0)]),
      ),
    };
    if (card.houseEnhancement) record.house_enhancement = canonicalText(card.houseEnhancement);
    if (card.isGigantic) record.is_gigantic = true;
    if (card.rarity) record.rarity = card.rarity;
    if (linkedCards(card).length) record.linked_cards = linkedCards(card).map(canonicalText);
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
    const picks = Math.max(1, picksPerPlayer());
    const cubeMax = Math.floor(state.pool.length / picks);
    // The ruleset cap only tightens the cube-size limit; without a stored cap the
    // classic 10-seat UI ceiling applies.
    const uiCeiling = state.rulesetMaxPlayers ?? 10;
    const maxPlayers = Math.min(cubeMax, uiCeiling);
    const previous = Number(elements.players.value);
    const options = [];
    for (let value = 2; value <= maxPlayers; value += 1) {
      const option = document.createElement('option');
      option.value = String(value);
      option.textContent = `${value} players`;
      options.push(option);
    }
    if (!options.length) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = 'Not enough cards';
      option.disabled = true;
      options.push(option);
      elements.players.replaceChildren(option);
      return 0;
    }
    elements.players.replaceChildren(...options);
    if (Number.isFinite(previous) && previous >= 2 && previous <= maxPlayers) {
      elements.players.value = String(previous);
    } else {
      elements.players.value = String(Math.max(2, Math.min(4, maxPlayers)));
    }
    return maxPlayers;
  }

  async function fetchStaticJson(filename) {
    const response = await fetch(`./data/${filename}`, { cache: 'no-store' });
    if (!response.ok) throw new Error(`${filename}: HTTP ${response.status}`);
    return response.json();
  }

  function createInfoCardReference(card, showLabel = true) {
    const reference = document.createElement('span');
    reference.className = 'info-card-reference';
    const image = document.createElement('img');
    setImage(image, card);
    image.classList.add('info-card-preview');
    image.tabIndex = 0;
    attachCardPreview(image, card);
    reference.append(image);
    if (showLabel) {
      const label = document.createElement('span');
      label.className = 'info-card-reference-label';
      label.tabIndex = 0;
      label.textContent = displayText(card.title);
      attachCardPreview(label, card);
      reference.append(label);
    }
    return reference;
  }

  function renderLinkedPackages(packages) {
    const body = elements.linkedPackagesBody;
    if (!body) return;
    const rows = [];
    for (const linkedPackage of packages) {
      const row = document.createElement('tr');
      const triggerCell = document.createElement('td');
      triggerCell.append(createInfoCardReference(linkedPackage.trigger));
      const companionsCell = document.createElement('td');
      const references = document.createElement('div');
      references.className = 'info-card-reference-list';
      for (const companion of linkedPackage.companions || []) {
        references.append(createInfoCardReference(companion));
      }
      companionsCell.append(references);
      row.append(triggerCell, companionsCell);
      rows.push(row);
    }
    if (!rows.length) {
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 2;
      cell.textContent = 'No linked packages are configured.';
      row.append(cell);
      rows.push(row);
    }
    body.replaceChildren(...rows);
  }

  function renderFillerTokens(tokens) {
    const body = elements.fillerTokensBody;
    if (!body) return;
    const rows = [];
    for (const entry of tokens) {
      const row = document.createElement('tr');
      const houseCell = document.createElement('td');
      if (entry.houseIcon) {
        const icon = document.createElement('img');
        icon.className = 'house-token-icon';
        icon.alt = '';
        icon.src = `./${entry.houseIcon}`;
        houseCell.append(icon);
      }
      houseCell.append(document.createTextNode(entry.houseName || houseName(entry.house)));
      const tokenCell = document.createElement('td');
      const tokenTitle = document.createElement('span');
      tokenTitle.tabIndex = 0;
      tokenTitle.textContent = displayText(entry.token?.title || entry.tokenName || 'Token');
      if (entry.token) attachCardPreview(tokenTitle, entry.token);
      tokenCell.append(tokenTitle);
      const previewCell = document.createElement('td');
      if (entry.token) previewCell.append(createInfoCardReference(entry.token, false));
      else previewCell.textContent = '—';
      row.append(houseCell, tokenCell, previewCell);
      rows.push(row);
    }
    if (!rows.length) {
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 3;
      cell.textContent = 'No filler-token mappings are configured.';
      row.append(cell);
      rows.push(row);
    }
    body.replaceChildren(...rows);
  }

  async function initializeLab() {
    try {
      const [catalog, linkedPackages, fillerTokens, rulesets] = await Promise.all([
        fetchStaticJson('presets.json'),
        fetchStaticJson('linked-packages.json'),
        fetchStaticJson('filler-tokens.json'),
        fetchStaticJson('rulesets.json').catch(() => null),
      ]);
      if (!Array.isArray(catalog) || !catalog.length) {
        throw new Error('No cube presets were bundled for the CubeForge Lab.');
      }
      state.presetCatalog = new Map(catalog.map((preset) => [preset.name, preset]));
      state.linkedPackages = Array.isArray(linkedPackages) ? linkedPackages : [];
      state.fillerTokens = Array.isArray(fillerTokens) ? fillerTokens : [];
      state.tokenNames = Object.fromEntries(
        state.fillerTokens.map((entry) => [entry.house, entry.token?.title || entry.tokenName]),
      );
      renderLinkedPackages(state.linkedPackages);
      renderFillerTokens(state.fillerTokens);

      const rulesetList = Array.isArray(rulesets) && rulesets.length
        ? rulesets
        : [FALLBACK_RULESET];
      state.rulesetCatalog = new Map(rulesetList.map((ruleset) => [ruleset.name, ruleset]));
      const rulesetOptions = rulesetList.map((ruleset) => {
        const option = document.createElement('option');
        option.value = ruleset.name;
        option.textContent = ruleset.displayName || ruleset.name;
        return option;
      });
      elements.ruleset.replaceChildren(...rulesetOptions);
      const initialRuleset = rulesetList.find((ruleset) => ruleset.defaultInLab) || rulesetList[0];
      elements.ruleset.value = initialRuleset.name;
      applyRulesetToInputs(initialRuleset);

      const options = catalog.map((preset) => {
        const option = document.createElement('option');
        option.value = preset.name;
        option.textContent = preset.displayName || preset.name;
        return option;
      });
      elements.preset.replaceChildren(...options);
      const initialPreset = catalog.find((preset) => preset.defaultInLab) || catalog[0];
      elements.preset.value = initialPreset.name;
      state.preset = initialPreset.name;
      await loadPreset(initialPreset.name);
    } catch (error) {
      elements.start.disabled = true;
      setNotice(elements.loadStatus, `Could not initialize the static Lab (${error.message}). Rebuild and serve the site over HTTP.`, 'error');
    }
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
      state.giganticSupportPool = Array.isArray(state.data.giganticSupportPool)
        ? state.data.giganticSupportPool : [];
      state.asDesignedAvailable = Boolean(state.data.asDesignedAvailable);
      elements.assignmentModeField.hidden = !state.asDesignedAvailable;
      elements.asDesignedToggle.checked = state.asDesignedAvailable;
      updateRulesetDisplays();
      const maxPlayers = updatePlayerOptions();
      elements.start.disabled = false;
      const presetLabel = state.presetCatalog.get(preset)?.displayName || preset;
      setNotice(
        elements.loadStatus,
        `${presetLabel} pool ready · ${state.pool.length} draftable copies · up to ${maxPlayers} seats.`,
        'good',
      );
      renderCubeContents();
    } catch (error) {
      state.data = null;
      state.pool = [];
      state.giganticSupportPool = [];
      state.asDesignedAvailable = false;
      elements.assignmentModeField.hidden = true;
      elements.asDesignedToggle.checked = false;
      updateRulesetDisplays();
      setNotice(elements.loadStatus, `Could not load the static card bundle (${error.message}). Serve the built site over HTTP and retry.`, 'error');
      renderCubeContents();
    }
  }

  function renderCubeContents() {
    if (!state.data || !elements.contentsList) {
      if (elements.contentsList) elements.contentsList.innerHTML = '<p class="empty-copy">Load a cube to browse its contents.</p>';
      if (elements.contentsSummary) elements.contentsSummary.textContent = 'No cube loaded.';
      return;
    }
    const presetDetails = state.presetCatalog.get(state.preset);
    const presetLabel = presetDetails?.displayName || state.preset;
    elements.contentsPresetTitle.textContent = presetLabel;
    elements.contentsDescription.textContent = presetDetails?.description || '';

    const byHouse = new Map();
    const draftCards = state.pool.filter((card) => !card.isToken);
    for (const card of draftCards) {
      if (!byHouse.has(card.house)) byHouse.set(card.house, { picks: new Map(), linked: new Map() });
      const group = byHouse.get(card.house);
      const key = card.title;
      if (!group.picks.has(key)) group.picks.set(key, { title: key, card, count: 0 });
      group.picks.get(key).count += 1;
      for (const companion of linkedCards(card)) {
        if (!group.linked.has(companion)) group.linked.set(companion, { title: companion, parent: card, count: 0 });
        group.linked.get(companion).count += 1;
      }
    }

    const query = String(elements.contentsSearch?.value || '').trim().toLocaleLowerCase();
    let visibleCopies = 0;
    let visibleTitles = 0;
    const sections = [];
    for (const house of [...byHouse.keys()].sort((a, b) => houseName(a).localeCompare(houseName(b)))) {
      const group = byHouse.get(house);
      const picks = [...group.picks.values()]
        .filter((entry) => !query || `${entry.title} ${houseName(house)}`.toLocaleLowerCase().includes(query))
        .sort((a, b) => a.title.localeCompare(b.title));
      const linked = [...group.linked.values()]
        .filter((entry) => !query || `${entry.title} ${houseName(house)} linked`.toLocaleLowerCase().includes(query))
        .sort((a, b) => a.title.localeCompare(b.title));
      if (!picks.length && !linked.length) continue;
      visibleCopies += picks.reduce((sum, entry) => sum + entry.count, 0);
      visibleTitles += picks.length;

      const details = document.createElement('details');
      details.className = 'cube-house-group';
      details.open = !query;
      const summary = document.createElement('summary');
      const houseIcon = document.createElement('img');
      houseIcon.className = 'contents-house-icon';
      houseIcon.alt = '';
      houseIcon.src = houseIconPath(house);
      const houseLabel = document.createElement('strong');
      houseLabel.textContent = houseName(house);
      const houseCount = document.createElement('span');
      const housePickCount = [...group.picks.values()].reduce((sum, entry) => sum + entry.count, 0);
      houseCount.textContent = `${housePickCount} picks · ${group.picks.size} titles`;
      summary.append(houseIcon, houseLabel, houseCount);
      details.append(summary);

      if (picks.length) {
        const pickHeading = document.createElement('p');
        pickHeading.className = 'contents-subheading';
        pickHeading.textContent = 'Draftable cards';
        details.append(pickHeading);
        const list = document.createElement('ul');
        list.className = 'contents-card-list';
        for (const entry of picks) {
          const row = document.createElement('li');
          const name = document.createElement('span');
          name.className = 'contents-card-name';
          name.tabIndex = 0;
          name.textContent = displayText(entry.title);
          attachCardPreview(name, entry.card);
          const count = document.createElement('span');
          count.className = 'contents-copy-count';
          count.textContent = `×${entry.count}`;
          row.append(name, count);
          list.append(row);
        }
        details.append(list);
      }

      if (linked.length) {
        const linkedHeading = document.createElement('p');
        linkedHeading.className = 'contents-subheading linked-subheading';
        linkedHeading.textContent = 'Linked companions · not draft picks';
        details.append(linkedHeading);
        const list = document.createElement('ul');
        list.className = 'contents-card-list linked-content-list';
        for (const entry of linked) {
          const row = document.createElement('li');
          const name = document.createElement('span');
          name.className = 'contents-card-name linked-content-name';
          name.tabIndex = 0;
          name.textContent = displayText(entry.title);
          attachCardPreview(name, linkedCardPreview(entry.title, entry.parent));
          const count = document.createElement('span');
          count.className = 'contents-copy-count';
          count.textContent = `×${entry.count} linked`;
          row.append(name, count);
          list.append(row);
        }
        details.append(list);
      }
      sections.push(details);
    }
    elements.contentsList.replaceChildren(...sections);
    if (!sections.length) {
      const empty = document.createElement('p');
      empty.className = 'empty-copy';
      empty.textContent = query ? 'No card titles match this filter.' : 'This preset has no draftable cards.';
      elements.contentsList.append(empty);
    }
    const totalTitles = new Set(draftCards.map((card) => card.title)).size;
    const linkedInstances = draftCards.reduce((sum, card) => sum + linkedCards(card).length, 0);
    elements.contentsSummary.textContent = `${draftCards.length} draftable copies · ${totalTitles} card titles · ${linkedInstances} automatic companion slots.`;
    elements.contentsCount.textContent = query
      ? `${visibleTitles} titles · ${visibleCopies} copies shown`
      : `${draftCards.length} copies`;
  }

  function getCurrentPack() {
    const direction = state.round % 2 === 0 ? 1 : -1;
    const seat = wrapIndex(state.humanIndex + state.pick * direction, state.playerCount);
    return state.packs[state.round * state.playerCount + seat];
  }

  // Bot drafting mirrors scripts/draft_simulator.py: AERC goals are a reference
  // for a barely-functional deck (stats keep counting past them), house
  // commitment ramps with slot counts, and a clearly great off-house card earns
  // a pivot — a real drafter changes direction when a card is good enough.
  const TARGET_STATS = {
    amberControl: 10, expectedAmber: 18, artifactControl: 1, creatureControl: 12,
  };
  const BEYOND_GOAL_RATE = 0.04;
  const HOUSE_PIVOT_RATIO = 1.5;
  const HOUSE_PIVOT_WEIGHT = 1.0;

  function synergyMatches(condition, cardHouse, relatedHouses) {
    if (!relatedHouses || relatedHouses.size === 0) return false;
    if (condition === 'house') return relatedHouses.has(cardHouse);
    if (condition === 'outOfHouse') {
      for (const other of relatedHouses) if (other !== cardHouse) return true;
      return false;
    }
    return true;
  }

  function buildBotContext(picks) {
    const houseSlotCounts = new Map();
    const traitHouses = new Map();
    const synergyRules = [];
    for (const pick of picks) {
      const house = pick.house;
      if (house) houseSlotCounts.set(house, (houseSlotCounts.get(house) || 0) + deckSlots(pick));
      for (const trait of pick.traits || []) {
        if (!trait) continue;
        if (!traitHouses.has(trait)) traitHouses.set(trait, new Set());
        if (house) traitHouses.get(trait).add(house);
      }
      for (const rule of pick.synergies || []) {
        if (rule && rule.trait && house) {
          synergyRules.push({
            house,
            trait: rule.trait,
            condition: rule.house || 'anyHouse',
            rating: Number(rule.rating) || 0,
          });
        }
      }
    }
    const topHouses = [...houseSlotCounts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .map(([house]) => house);
    const currentStats = {
      amberControl: 0, expectedAmber: 0, artifactControl: 0, creatureControl: 0,
    };
    const usedSlots = new Map();
    for (const pick of picks) {
      const house = pick.house;
      if (!topHouses.includes(house) || (usedSlots.get(house) || 0) >= 12) continue;
      usedSlots.set(house, (usedSlots.get(house) || 0) + deckSlots(pick));
      const stats = pick.stats || {};
      for (const key of Object.keys(TARGET_STATS)) currentStats[key] += Number(stats[key]) || 0;
    }
    return { houseSlotCounts, traitHouses, synergyRules, topHouses, currentStats };
  }

  function botEnhancementScore(card, ctx) {
    const current = ctx.currentStats;
    const wantAmber = current.amberControl < TARGET_STATS.amberControl;
    const wantControl = current.creatureControl < TARGET_STATS.creatureControl;
    const weights = {
      'Enh.Amber': 0.90,
      'Enh.Capture': wantAmber ? 0.48 : 0.30,
      'Enh.Draw': 0.65,
      'Enh.Damage': wantControl ? 0.50 : 0.32,
      'Enh.Discard': 0.55,
      'Enh.Power': wantControl ? 0.50 : 0.34,
    };
    let score = 0;
    for (const [key, weight] of Object.entries(weights)) {
      score += weight * Math.max(0, Number(card.enhancements?.[key]) || 0);
    }
    if (card.houseEnhancement) {
      score += ctx.topHouses.includes(card.houseEnhancement) ? 1.15 : 0.45;
    }
    return score;
  }

  function botPickDetails(card, ctx, picksSoFar) {
    const stats = card.stats || {};
    const house = card.house;
    const slots = deckSlots(card);
    const slotCount = ctx.houseSlotCounts.get(house) || 0;

    // Two-way synergy, scaled ×0.30 so it complements rather than swamps stats.
    let synergyRaw = 0;
    for (const rule of card.synergies || []) {
      if (!rule || !rule.trait) continue;
      if (synergyMatches(rule.house || 'anyHouse', house, ctx.traitHouses.get(rule.trait))) {
        synergyRaw += Number(rule.rating) || 0;
      }
    }
    const candidateTraits = new Set((card.traits || []).filter(Boolean));
    if (candidateTraits.size) {
      for (const rule of ctx.synergyRules) {
        if (candidateTraits.has(rule.trait)
          && synergyMatches(rule.condition, rule.house, new Set([house]))) {
          synergyRaw += 0.5 * rule.rating;
        }
      }
    }
    const synergy = 0.30 * synergyRaw;

    // House commitment weight using effective deck slots.
    let houseWeight;
    if (slotCount >= 12) {
      houseWeight = 0.30;
    } else if (ctx.topHouses.includes(house)) {
      houseWeight = slotCount + slots > 12 ? 0.65 : 1.0 + Math.min(slotCount, 11) * 0.045;
    } else if (ctx.topHouses.length >= 3) {
      houseWeight = picksSoFar < 8 ? 0.65 : picksSoFar < 16 ? 0.42 : 0.25;
      if (card.houseEnhancement && ctx.topHouses.includes(card.houseEnhancement)) {
        houseWeight = Math.min(0.80, houseWeight + 0.20);
      }
    } else {
      houseWeight = 1.0;
    }

    // AERC reference goals with a beyond-goal floor: surplus stats keep counting.
    let statValue = 0;
    for (const [key, goal] of Object.entries(TARGET_STATS)) {
      const value = Number(stats[key]) || 0;
      const shortfall = Math.max(0, goal - (ctx.currentStats[key] || 0));
      statValue += 0.1 * shortfall * value + BEYOND_GOAL_RATE * value;
    }
    statValue += 0.10 * (Number(stats.efficiency) || 0) + 0.08 * (Number(stats.recursion) || 0);

    const enhancements = botEnhancementScore(card, ctx);

    // Gigantic & linked-package mechanics.
    let mechanics = 0;
    if (card.isGigantic) mechanics += slotCount + 2 <= 12 ? 1.6 : -0.8;
    const companions = nonSelfLinkedCards(card);
    if (companions.length) {
      let companionValue = 0;
      for (const title of companions) {
        const detail = state.data?.linkedCardDetails?.[title];
        const companionStats = (detail && detail.stats) || {};
        companionValue += (
          (Number(companionStats.expectedAmber) || 0)
          + (Number(companionStats.amberControl) || 0)
          + (Number(companionStats.creatureControl) || 0)
        ) * 0.25 + 0.35;
      }
      mechanics += slotCount + slots <= 12 ? companionValue : -0.5;
    }

    return {
      raw: statValue + synergy + enhancements + mechanics,
      weight: houseWeight,
      fits: slotCount + slots <= 12,
    };
  }

  function applyHouseWeight(raw, weight) {
    const tieBias = (weight - 1.0) * 0.05;
    if (raw >= 0) return raw * weight + tieBias;
    return raw / Math.max(weight, 0.1) + tieBias;
  }

  function chooseBotPick(pack, picks) {
    const ctx = buildBotContext(picks);
    const scored = pack.map((card) => ({ card, ...botPickDetails(card, ctx, picks.length) }));
    // House pivot: a card clearly stronger than the best committed option in
    // this pack earns full weight off-house, deck slots permitting.
    const committedBest = scored.reduce(
      (best, row) => (row.weight >= 1 && row.raw > 0 ? Math.max(best ?? 0, row.raw) : best),
      null,
    );
    let bestIndex = 0;
    let bestScore = -Infinity;
    for (let index = 0; index < scored.length; index += 1) {
      const row = scored[index];
      let weight = row.weight;
      if (committedBest !== null
        && row.raw > 0
        && weight < 1
        && row.fits
        && row.raw >= HOUSE_PIVOT_RATIO * committedBest) {
        weight = HOUSE_PIVOT_WEIGHT;
      }
      const total = applyHouseWeight(row.raw, weight) + state.rng() * 0.001;
      if (total > bestScore) {
        bestScore = total;
        bestIndex = index;
      }
    }
    return { index: bestIndex, score: bestScore };
  }

  function startDraft() {
    if (!state.pool.length) return;
    syncShapeFromInputs();
    updateRulesetDisplays();
    const playerCount = Number(elements.players.value);
    if (!Number.isFinite(playerCount) || playerCount < 2) {
      setNotice(elements.loadStatus, 'Choose at least two players for this draft.', 'error');
      return;
    }
    const needed = playerCount * picksPerPlayer();
    if (state.pool.length < needed) {
      setNotice(elements.loadStatus, `This preset has ${state.pool.length} draftable copies; ${playerCount} seats need ${needed} (${state.numPacks} packs × ${state.packSize} cards). Choose fewer players or smaller packs.`, 'error');
      return;
    }
    switchTab('draft-view');
    const typedSeed = elements.seed.value.trim();
    state.seed = typedSeed ? Number.parseInt(typedSeed, 10) : Math.floor(Math.random() * 0xFFFFFFFF);
    if (!Number.isFinite(state.seed)) state.seed = Math.floor(Math.random() * 0xFFFFFFFF);
    state.rng = mulberry32(state.seed);
    elements.draftSeedFootnote.textContent = (
      `Draft seed: ${state.seed} · keep this with the preset, ruleset, and assignment mode to reproduce the draft.`
    );
    elements.draftSeedFootnote.hidden = false;
    const useAsDesigned = state.asDesignedAvailable && elements.asDesignedToggle.checked;
    let draftPool;
    if (useAsDesigned) {
      draftPool = state.pool.map(copyCard);
    } else {
      const houses = state.data.housesInCube || [];
      const houseRng = mulberry32((state.seed ^ 0x9E3779B9) >>> 0);
      const enhancementRng = mulberry32((state.seed ^ 0xBF58476D) >>> 0);
      const houseEnhancementRng = mulberry32((state.seed ^ 0x94D049BB) >>> 0);
      const supportRng = mulberry32((state.seed ^ 0xD1B54A32) >>> 0);
      draftPool = assignHouses(state.pool, houses, houseRng);
      draftPool = assignHouseEnhancements(
        draftPool,
        state.data.houseEnhancementRate,
        houses,
        houseEnhancementRng,
      );
      draftPool = assignEnhancements(
        draftPool,
        state.data.enhancementInventory || {},
        enhancementRng,
      );
      if (state.giganticSupportPool.length && draftPool.some((card) => card.isGigantic)) {
        draftPool = assignGiganticSupports(draftPool, state.giganticSupportPool, supportRng);
      }
    }
    state.playerCount = playerCount;
    state.players = Array.from({ length: playerCount }, () => []);
    state.botLogs = Array.from({ length: playerCount }, () => []);
    state.packs = Array.from({ length: playerCount * state.numPacks }, () => []);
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

    const shuffled = shuffle([...draftPool], state.rng);
    for (let packIndex = 0; packIndex < state.packs.length; packIndex += 1) {
      state.packs[packIndex] = shuffled.splice(0, state.packSize);
    }
    elements.draftExports.hidden = true;
    elements.packEmpty.hidden = true;
    elements.deckTab.hidden = true;
    elements.openDeckbuilder.hidden = true;
    elements.openDeckbuilder.disabled = true;
    elements.pickTotal.textContent = `0 / ${picksPerPlayer()}`;
    setShapeControlsDisabled(true);
    renderPickSummary();
    renderPack();
    const modeSummary = useAsDesigned
      ? 'as-designed variable assignments'
      : 'seeded randomized variable assignments';
    setNotice(
      elements.loadStatus,
      `Draft started · ${state.preset} preset · ${state.numPacks} packs × ${state.packSize} cards · ${modeSummary}. Picks stay in memory unless downloaded.`,
      'good',
    );
  }

  function renderPack() {
    elements.packGrid.replaceChildren();
    if (state.finished) {
      elements.packTitle.textContent = 'Draft complete';
      elements.packCount.textContent = 'Complete';
      elements.draftProgress.textContent = `All ${state.numPacks} rounds complete`;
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
    elements.draftProgress.textContent = `Round ${state.round + 1} of ${state.numPacks} · Pick ${state.pick + 1} of ${state.packSize} · ${state.playerCount} seats`;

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
        pick: state.round * state.packSize + state.pick + 1,
        card: serializedCard(botCard, state.botLogs[seat].length),
        score: Number(choice.score.toFixed(3)),
      });
    }

    state.pick += 1;
    if (state.pick >= state.packSize) {
      state.round += 1;
      state.pick = 0;
    }
    renderPickSummary();
    elements.openDeckbuilder.disabled = true;
    if (state.round >= state.numPacks) finishDraft();
    else renderPack();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  }

  function finishDraft() {
    state.finished = true;
    elements.draftExports.hidden = false;
    elements.deckTab.hidden = false;
    elements.openDeckbuilder.hidden = false;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.packEmpty.querySelector('p').textContent = 'Your card pool is ready. Open the deckbuilder to compare houses or download the files you want.';
    elements.packTitle.textContent = 'Draft complete';
    elements.packCount.textContent = 'Complete';
    elements.draftProgress.textContent = `All ${state.numPacks} rounds complete`;
    elements.openDeckbuilder.disabled = state.players[0].length === 0;
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  }

  function renderPickSummary() {
    const picks = state.players[0] || [];
    elements.pickTotal.textContent = `${picks.length} / ${picksPerPlayer()}`;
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
    result._meta = { preset: state.preset, seed: state.seed, players: state.playerCount, rounds: state.numPacks, packSize: state.packSize, ruleset: state.ruleset, fillPodWithTokens: state.fillTokens };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-draft-${stamp}.json`);
  }

  function exportBotPicks() {
    const result = {
      preset: state.preset,
      seed: state.seed,
      _meta: { preset: state.preset, seed: state.seed, players: state.playerCount, rounds: state.numPacks, packSize: state.packSize, ruleset: state.ruleset, fillPodWithTokens: state.fillTokens },
      players: state.botLogs.slice(1).map((picks, index) => ({
        player: `Player ${index + 2}`,
        picks,
      })),
    };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-bot-picks-${stamp}.json`);
  }

  function buildHouseMap() {
    const draftedByHouse = new Map();
    const companionTitlesByHouse = new Map();
    for (const card of state.players[0] || []) {
      if (!state.tokenNames[card.house]) continue;
      if (!draftedByHouse.has(card.house)) draftedByHouse.set(card.house, []);
      draftedByHouse.get(card.house).push(card);
      if (!companionTitlesByHouse.has(card.house)) companionTitlesByHouse.set(card.house, new Set());
      for (const companion of nonSelfLinkedCards(card)) companionTitlesByHouse.get(card.house).add(companion);
    }

    const byHouse = new Map();
    for (const [house, cards] of draftedByHouse) {
      const linkedTitles = companionTitlesByHouse.get(house) || new Set();
      // Companion-only cards belong to their trigger; self-linked triggers stay selectable.
      byHouse.set(house, cards.filter((card) => !linkedTitles.has(card.title)));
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
      for (const companion of nonSelfLinkedCards(card)) reservedCompanions.add(companion);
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
      elements.generateArchonCard.disabled = true;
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
      choice.title = `${houseName(house)} filler token: ${state.tokenNames[house]}`;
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
      const tokenTooltip = `${houseName(house)} filler token: ${state.tokenNames[house]}`;
      title.title = tokenTooltip;
      title.setAttribute('aria-label', `${houseName(house)} house. ${state.tokenNames[house]} token.`);
      const slotLabel = document.createElement('p');
      slotLabel.className = 'house-slot-status';
      state.slotLabels.set(house, slotLabel);
      header.title = tokenTooltip;
      slotLabel.title = tokenTooltip;
      header.append(title, slotLabel);
      const list = document.createElement('div');
      list.className = 'house-card-list';

      for (const card of cards) {
        const row = document.createElement('div');
        row.className = 'deck-card-row';
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = selected.has(card.copyId);
        const packageCards = linkedCards(card);
        checkbox.setAttribute('aria-label', `Select ${displayText(card.title)}${packageCards.length ? ` and its ${packageCards.length} linked card${packageCards.length === 1 ? '' : 's'}` : ''}`);
        checkbox.title = packageCards.length
          ? `Selecting this card also includes: ${packageCards.map(displayText).join(', ')}`
          : `Select ${displayText(card.title)}`;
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

        for (const companion of packageCards) {
          const linkedRow = document.createElement('div');
          linkedRow.className = 'deck-card-row deck-linked-row';
          const marker = document.createElement('span');
          marker.className = 'linked-row-mark';
          marker.setAttribute('aria-hidden', 'true');
          marker.textContent = '↳';
          const linkedName = document.createElement('span');
          linkedName.className = 'card-name linked-card-name';
          linkedName.tabIndex = 0;
          linkedName.textContent = displayText(companion);
          linkedName.title = `Automatically included with ${displayText(card.title)}`;
          attachCardPreview(linkedName, linkedCardPreview(companion, card));
          const linkedTag = document.createElement('span');
          linkedTag.className = 'card-tags';
          linkedTag.textContent = 'Linked · +1 slot';
          linkedRow.append(marker, linkedName, linkedTag);
          list.append(linkedRow);
        }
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
      if (!state.tokenNames[house]) throw new Error(`No filler token is configured for ${house}.`);
      const entries = [];
      const linkedCompanions = new Set();
      const selectedTitles = new Set();

      for (const card of chosen[house]) {
        if (!card || !card.copyId) throw new Error('A selected card is missing its copy ID.');
        if (seenCopyIds.has(card.copyId)) throw new Error(`Card copy selected more than once: ${card.copyId}`);
        seenCopyIds.add(card.copyId);
        if (card.house !== house) throw new Error(`${displayText(card.title)} does not belong to ${house}.`);
        if (linkedCompanions.has(card.title)) {
          throw new Error(`Linked companion “${displayText(card.title)}” is already included by its trigger.`);
        }
        selectedTitles.add(card.title);

        if (card.isGigantic) {
          giganticCount += 1;
          const base = serializedCard(card, deck.length + entries.length);
          entries.push({
            ...base,
            card: `${canonicalText(card.title)} (Top Half)`,
            gigantic_title: canonicalText(card.title),
            is_gigantic: true,
            is_gigantic_half: true,
            half: 'top',
          });
          entries.push({
            id: deck.length + entries.length + 2,
            card: `${canonicalText(card.title)} (Bottom Half)`,
            gigantic_title: canonicalText(card.title),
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
          const isSelfLink = companion === card.title;
          if (!isSelfLink && selectedTitles.has(companion)) {
            throw new Error(`Linked companion “${displayText(companion)}” was also selected manually in ${house}.`);
          }
          if (!isSelfLink) linkedCompanions.add(companion);
          linkedAdded += 1;
          entries.push({
            id: deck.length + entries.length + 1,
            card: canonicalText(companion),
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
      const tokenCount = state.fillTokens ? 12 - slots : 0;
      tokensPerHouse[house] = tokenCount;
      for (let index = 0; index < tokenCount; index += 1) {
        deck.push({
          id: deck.length + 1,
          card: state.tokenNames[house],
          house,
          copy_id: `token:${house}:${index + 1}`,
          amber: 0,
          enhancements: {},
          is_token: true,
        });
      }
    }

    if (state.fillTokens && deck.length !== 36) {
      throw new Error(`Internal deck error: expected 36 cards, got ${deck.length}.`);
    }
    if (!state.fillTokens && deck.length > 36) {
      throw new Error(`Internal deck error: expected at most 36 drafted cards, got ${deck.length}.`);
    }
    return {
      houses,
      cards: deck,
      tokens_per_house: tokensPerHouse,
      gigantic_count: giganticCount,
      linked_cards_added: linkedAdded,
      fill_pod_with_tokens: state.fillTokens,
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
        if (!valid) {
          label.textContent = `${slots}/12 slots · choose 6–12`;
        } else if (state.fillTokens) {
          label.textContent = `${slots}/12 slots · +${tokenCount} ${state.tokenNames[house]} tokens`;
        } else {
          label.textContent = `${slots}/12 slots · token filler off`;
        }
        label.classList.toggle('invalid', !valid);
      }
    }

    state.currentDeck = null;
    elements.downloadDeck.disabled = true;
    elements.generateArchonCard.disabled = true;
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
      elements.generateArchonCard.disabled = false;
      const readyMessage = state.fillTokens
        ? 'Legal 36-card deck ready. Export JSON or generate an Archon-style image; neither downloads until you click its button.'
        : `Deck ready with ${deck.cards.length} drafted slots (token filler off). Export JSON or generate an Archon-style image; neither downloads until you click its button.`;
      setNotice(elements.deckStatus, readyMessage, 'good');
    } catch (error) {
      setNotice(elements.deckStatus, error.message, 'error');
    }
  }

  function exportDeck() {
    if (!state.currentDeck) return;
    const metadata = {
      preset: state.preset,
      seed: state.seed,
      players: state.playerCount,
      rounds: state.numPacks,
      packSize: state.packSize,
      ruleset: state.ruleset,
      fillPodWithTokens: state.fillTokens,
    };
    const filename = `cubeforge-deck-${state.preset}-seed-${state.seed}-${new Date().toISOString().slice(0, 10)}.json`;
    downloadJson({
      ...state.currentDeck,
      sideboard_count: state.sideboardCount,
      preset: state.preset,
      seed: state.seed,
      _meta: metadata,
    }, filename);
  }

  function loadCanvasImage(source) {
    return new Promise((resolve) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = () => resolve(null);
      image.src = source;
    });
  }

  function roundedRectPath(context, x, y, width, height, radius) {
    const r = Math.min(radius, width / 2, height / 2);
    context.beginPath();
    context.moveTo(x + r, y);
    context.arcTo(x + width, y, x + width, y + height, r);
    context.arcTo(x + width, y + height, x, y + height, r);
    context.arcTo(x, y + height, x, y, r);
    context.arcTo(x, y, x + width, y, r);
    context.closePath();
  }

  function fitCanvasText(context, value, maxWidth) {
    let text = displayText(value);
    if (context.measureText(text).width <= maxWidth) return text;
    while (text.length > 1 && context.measureText(`${text}…`).width > maxWidth) {
      text = text.slice(0, -1);
    }
    return `${text}…`;
  }

  async function generateArchonCard() {
    const deck = state.currentDeck;
    if (!deck) return;
    elements.generateArchonCard.disabled = true;
    elements.generateArchonCard.textContent = 'Generating…';
    try {
      const iconSources = new Set();
      for (const house of deck.houses) iconSources.add(houseIconPath(house));
      for (const card of deck.cards) {
        if (card.house_enhancement) iconSources.add(houseIconPath(card.house_enhancement));
        for (const [key, count] of Object.entries(card.enhancements || {})) {
          if (Number(count) > 0) iconSources.add(`./assets/enhancements/${encodeURIComponent(key.slice(4).toLowerCase())}.png`);
        }
      }
      const loadedIcons = await Promise.all(
        [...iconSources].map(async (source) => [source, await loadCanvasImage(source)]),
      );
      const icons = new Map(loadedIcons);

      const canvas = document.createElement('canvas');
      canvas.width = 1400;
      canvas.height = 1000;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas is unavailable in this browser.');

      context.fillStyle = '#464a40';
      context.fillRect(0, 0, canvas.width, canvas.height);
      roundedRectPath(context, 14, 14, 1372, 972, 25);
      context.fillStyle = '#24291f';
      context.fill();
      roundedRectPath(context, 23, 23, 1354, 954, 20);
      const paper = context.createLinearGradient(0, 24, 0, 976);
      paper.addColorStop(0, '#e8e3d2');
      paper.addColorStop(.48, '#ded8c6');
      paper.addColorStop(1, '#d0c9b5');
      context.fillStyle = paper;
      context.fill();
      context.save();
      roundedRectPath(context, 23, 23, 1354, 954, 20);
      context.clip();
      let grainSeed = 17;
      const nextGrain = () => {
        grainSeed = (grainSeed * 9301 + 49297) % 233280;
        return grainSeed / 233280;
      };
      for (let index = 0; index < 3600; index += 1) {
        const x = 26 + nextGrain() * 1348;
        const y = 26 + nextGrain() * 948;
        context.fillStyle = nextGrain() > .52 ? 'rgba(78, 70, 52, .045)' : 'rgba(255, 255, 246, .12)';
        context.fillRect(x, y, 1 + nextGrain() * 2, 1 + nextGrain() * 2);
      }
      context.restore();
      roundedRectPath(context, 23, 23, 1354, 954, 20);
      context.strokeStyle = '#777667';
      context.lineWidth = 3;
      context.stroke();
      roundedRectPath(context, 31, 31, 1338, 938, 16);
      context.strokeStyle = 'rgba(62, 64, 53, .54)';
      context.lineWidth = 1;
      context.stroke();

      roundedRectPath(context, 310, 38, 780, 63, 28);
      context.fillStyle = '#c3c0ae';
      context.fill();
      context.strokeStyle = '#55564d';
      context.lineWidth = 3;
      context.stroke();
      context.textAlign = 'center';
      context.fillStyle = '#24271f';
      context.font = 'bold 30px Georgia, serif';
      context.fillText('DECK LIST', 700, 79);
      context.font = 'bold 13px system-ui, sans-serif';
      context.fillStyle = '#67685d';
      context.fillText(`DRAFT SEED · ${state.seed}`, 700, 128);
      context.textAlign = 'left';

      const left = 55;
      const gap = 24;
      const columnWidth = 414;
      const headerY = 158;
      const rowStartY = 230;
      const rowHeight = 54;
      const iconSize = 18;
      const orderedEnhancements = ENHANCEMENT_KEYS;
      for (let houseIndex = 0; houseIndex < deck.houses.length; houseIndex += 1) {
        const house = deck.houses[houseIndex];
        const x = left + houseIndex * (columnWidth + gap);
        if (houseIndex > 0) {
          context.beginPath();
          context.moveTo(x - gap / 2, 151);
          context.lineTo(x - gap / 2, 906);
          context.strokeStyle = 'rgba(63, 64, 53, .58)';
          context.lineWidth = 1.3;
          context.stroke();
        }

        const houseSource = houseIconPath(house);
        const houseImage = icons.get(houseSource);
        if (houseImage) {
          context.drawImage(houseImage, x, headerY, 38, 38);
        } else {
          context.fillStyle = HOUSE_COLORS[house] || '#596174';
          context.beginPath();
          context.arc(x + 19, headerY + 19, 18, 0, Math.PI * 2);
          context.fill();
          context.fillStyle = '#f6f1df';
          context.font = 'bold 21px Georgia, serif';
          context.fillText('◇', x + 6, headerY + 27);
        }
        context.fillStyle = '#22251e';
        context.font = 'bold 25px Georgia, serif';
        context.fillText(fitCanvasText(context, houseName(house), columnWidth - 52), x + 49, headerY + 27);
        context.beginPath();
        context.moveTo(x, 207);
        context.lineTo(x + columnWidth, 207);
        context.strokeStyle = '#4b4c43';
        context.lineWidth = 2;
        context.stroke();

        const cards = deck.cards.filter((card) => card.house === house);
        cards.forEach((card, rowIndex) => {
          const y = rowStartY + rowIndex * rowHeight;
          if (rowIndex > 0) {
            context.beginPath();
            context.moveTo(x + 4, y - 10);
            context.lineTo(x + columnWidth - 4, y - 10);
            context.strokeStyle = 'rgba(75, 74, 62, .15)';
            context.lineWidth = 1;
            context.stroke();
          }

          const markerX = x + 8;
          const markerY = y + 3;
          context.beginPath();
          if (card.is_token) {
            context.arc(markerX + 8, markerY + 8, 7, 0, Math.PI * 2);
            context.fillStyle = HOUSE_COLORS[house] || '#596174';
            context.fill();
          } else {
            context.moveTo(markerX + 8, markerY);
            context.lineTo(markerX + 16, markerY + 8);
            context.lineTo(markerX + 8, markerY + 16);
            context.lineTo(markerX, markerY + 8);
            context.closePath();
            context.fillStyle = card.is_linked ? '#2d8b9b' : (card.is_gigantic_half ? '#b8862c' : '#f8f5e8');
            context.fill();
            context.strokeStyle = card.is_linked ? '#1b6670' : '#5f6257';
            context.lineWidth = 1.2;
            context.stroke();
          }

          const number = String(rowIndex + 1).padStart(2, '0');
          context.textAlign = 'right';
          context.fillStyle = '#53564d';
          context.font = 'bold 13px system-ui, sans-serif';
          context.fillText(number, x + 47, y + 16);
          context.textAlign = 'left';

          const enhancementIcons = [];
          if (card.house_enhancement) enhancementIcons.push(houseIconPath(card.house_enhancement));
          for (const key of orderedEnhancements) {
            const count = Number(card.enhancements?.[key] || 0);
            const source = `./assets/enhancements/${encodeURIComponent(key.slice(4).toLowerCase())}.png`;
            for (let iconIndex = 0; iconIndex < count; iconIndex += 1) enhancementIcons.push(source);
          }
          const renderedIcons = enhancementIcons.slice(0, 5);
          const cardTag = card.is_linked ? 'LINKED' : (card.is_token ? 'TOKEN' : '');
          const tagWidth = cardTag ? 58 : 0;
          const iconWidth = renderedIcons.length * 19;
          const iconStart = x + columnWidth - 7 - iconWidth;
          const tagStart = iconStart - tagWidth - (tagWidth ? 7 : 0);
          const textRight = Math.max(x + 245, tagStart - 8);
          context.fillStyle = card.is_linked ? '#087c8d' : (card.is_token ? '#6a6a5d' : '#2a2c26');
          context.font = card.is_token ? '16px Georgia, serif' : 'bold 16px Georgia, serif';
          const name = fitCanvasText(context, card.card || 'Card', textRight - (x + 58));
          context.fillText(name, x + 58, y + 17);

          if (cardTag) {
            context.fillStyle = card.is_linked ? '#087c8d' : '#7b7564';
            context.font = 'bold 10px system-ui, sans-serif';
            context.fillText(cardTag, tagStart, y + 15);
          }
          renderedIcons.forEach((source, iconIndex) => {
            const image = icons.get(source);
            if (image) context.drawImage(image, iconStart + iconIndex * 19, y - 1, iconSize, iconSize);
          });
        });

        const tokenCount = Number(deck.tokens_per_house?.[house] || 0);
        const tokenWord = state.tokenNames[house] || 'token';
        const tokenLine = state.fillTokens
          ? `${tokenCount} ${tokenWord} token${tokenCount === 1 ? '' : 's'} included`
          : 'token filler off';
        context.fillStyle = '#64665c';
        context.font = '12px system-ui, sans-serif';
        context.fillText(tokenLine, x + 2, 908);
      }

      context.textAlign = 'center';
      context.fillStyle = '#636458';
      context.font = 'bold 12px system-ui, sans-serif';
      context.fillText('CUBEFORGE · ARCHON DECK', 700, 950);
      context.textAlign = 'left';

      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
      if (!blob) throw new Error('The browser could not render the Archon Card image.');
      const date = new Date().toISOString().slice(0, 10);
      const filename = `cubeforge-archon-card-${state.preset}-seed-${state.seed}-${date}.png`;
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.style.display = 'none';
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice(elements.deckStatus, `Archon Card image downloaded as ${filename}.`, 'good');
    } catch (error) {
      setNotice(elements.deckStatus, error.message || 'Could not generate the Archon Card image.', 'error');
    } finally {
      elements.generateArchonCard.textContent = 'Generate Archon Card';
      elements.generateArchonCard.disabled = !state.currentDeck;
    }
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
    if (viewId === 'contents-view') renderCubeContents();
  }

  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });
  elements.start.addEventListener('click', startDraft);
  elements.contentsSearch.addEventListener('input', renderCubeContents);
  elements.openDeckbuilder.addEventListener('click', () => switchTab('deck-view'));
  elements.downloadDraft.addEventListener('click', exportDraft);
  elements.downloadBotPicks.addEventListener('click', exportBotPicks);
  elements.downloadDeck.addEventListener('click', exportDeck);
  elements.generateArchonCard.addEventListener('click', generateArchonCard);
  elements.ruleset.addEventListener('change', () => {
    const ruleset = state.rulesetCatalog.get(elements.ruleset.value);
    if (!ruleset) return;
    // "Custom" reveals the pack inputs and keeps whatever shape is currently set,
    // so switching from a stored ruleset starts from that ruleset's values.
    applyRulesetToInputs(ruleset, { keepShape: ruleset.name === 'custom' });
    updateRulesetDisplays();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  });
  for (const input of [elements.packSize, elements.numPacks]) {
    input.addEventListener('input', () => {
      syncShapeFromInputs();
      updateRulesetDisplays();
      if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
    });
  }
  elements.fillTokensToggle.addEventListener('change', () => {
    syncShapeFromInputs();
    updateRulesetDisplays();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  });
  elements.preset.addEventListener('change', async () => {
    if (state.players[0]?.length && !window.confirm('Change preset and discard the in-memory draft?')) {
      elements.preset.value = state.preset;
      return;
    }
    state.players = [];
    state.seed = null;
    elements.draftSeedFootnote.hidden = true;
    elements.draftSeedFootnote.textContent = '';
    state.finished = false;
    elements.deckTab.hidden = true;
    elements.openDeckbuilder.hidden = true;
    elements.openDeckbuilder.disabled = true;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.draftExports.hidden = true;
    renderPickSummary();
    elements.pickTotal.textContent = `0 / ${picksPerPlayer()}`;
    elements.openDeckbuilder.disabled = true;
    setShapeControlsDisabled(false);
    renderDeckbuilder();
    await loadPreset(elements.preset.value);
  });

  initializeLab();
})();
