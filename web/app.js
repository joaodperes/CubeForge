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
  const STORAGE_KEYS = {
    displayName: 'cubeforge.displayName',
    playerNumber: 'cubeforge.playerNumber',
    rooms: 'cubeforge.rooms',
    hostToken: (roomId) => `cubeforge.hostToken.${roomId}`,
  };
  const CLIENT_ID_KEY = 'cubeforge.clientId';
  const ROOM_CHANNEL_NAME = 'cubeforge-lab-rooms';
  const ROOM_STATES = ['off', 'ai', 'human'];
  const MAX_DISPLAY_NAME = 24;
  const elements = {
    preset: $('#preset-select'),
    ruleset: $('#ruleset-select'),
    packSize: $('#pack-size-input'),
    packSizeField: $('#pack-size-field'),
    numPacks: $('#num-packs-input'),
    numPacksField: $('#num-packs-field'),
    fillTokensToggle: $('#fill-tokens-toggle'),
    fillTokensField: $('#fill-tokens-field'),
    seed: $('#seed-input'),
    assignmentModeField: $('#assignment-mode-field'),
    asDesignedToggle: $('#as-designed-toggle'),
    disconnectPanel: $('#disconnect-panel'),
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
    contentsSearch: $('#contents-search'),
    contentsCount: $('#contents-count'),
    contentsList: $('#cube-contents-list'),
    contentsView: $('#contents-view'),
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
    restartDraft: $('#restart-draft'),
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
    lobbyNotice: $('#lobby-notice'),
    activeRoomPanel: $('#active-room-panel'),
    roomCreationPanel: $('#room-creation-panel'),
    roomTitle: $('#room-title'),
    roomCodeChip: $('#room-code-chip'),
    roomHostChip: $('#room-host-chip'),
    roomConfigSummary: $('#room-config-summary'),
    roomConfigSummaryNew: $('#room-config-summary-new'),
    copyRoomCode: $('#copy-room-code'),
    leaveRoom: $('#leave-room'),
    pendingJoins: $('#pending-joins'),
    seatCountMinus: $('#seat-count-minus'),
    seatCountPlus: $('#seat-count-plus'),
    fillSeatsAi: $('#fill-seats-ai'),
    seatCountValue: $('#seat-count-value'),
    seatMaxValue: $('#seat-max-value'),
    seatGrid: $('#seat-grid'),
    seatHelper: $('#seat-helper'),
    startRoomHint: $('#start-room-hint'),
    startRoomDraft: $('#start-room-draft'),
    roomPasswordStatus: $('#room-password-status'),
    roomCreated: $('#room-created'),
    roomStatus: $('#room-status'),
    roomNameInput: $('#room-name-input'),
    roomPasswordInput: $('#room-password-input'),
    createRoom: $('#create-room'),
    changeNameButton: $('#change-name-button'),
    playerNameDisplay: $('#player-name-display'),
    roomList: $('#room-list'),
    roomListCount: $('#room-list-count'),
    roomBrowserPanel: $('#room-browser-panel'),
    collapseNewRoom: $('#collapse-new-room'),
    collapseOpenRooms: $('#collapse-open-rooms'),
    nameDialog: $('#name-dialog'),
    nameForm: $('#name-form'),
    displayNameInput: $('#display-name-input'),
    nameError: $('#name-error'),
    nameCancel: $('#name-cancel'),
    nameSave: $('#name-save'),
    passwordDialog: $('#password-dialog'),
    passwordForm: $('#password-form'),
    passwordRoomName: $('#password-room-name'),
    passwordEntry: $('#room-password-entry'),
    passwordError: $('#password-error'),
    passwordCancel: $('#password-cancel'),
    passwordSubmit: $('#password-submit'),
    turnBanner: $('#turn-banner'),
    turnBannerKicker: $('#turn-banner-kicker'),
    turnBannerTitle: $('#turn-banner-title'),
    turnBannerNote: $('#turn-banner-note'),
    draftSeatRoster: $('#draft-seat-roster'),
    picksHeading: $('#picks-heading'),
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

  let draftFinishedAnnounced = false;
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
    seatCursor: 0,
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
    rooms: [],
    activeRoom: null,
    mySeat: -1,
    myClientId: '',
    displayName: '',
    draftSeats: [],
    draftRoomId: '',
    draftCoordinatorId: '',
    draftConfig: null,
    pendingJoinRoomId: '',
    namePromptResolve: null,
    passwordPromptResolve: null,
    roomChannel: null,
    remote: null,
    remoteSubscriptionRoom: '',
    remoteJoinRequestsRoom: '',
    pendingJoins: [],
    remoteErrorShown: '',
    presence: {},
    packTiles: null,
    resync: null,
    disconnectSeat: null,
    resyncVoteCooldownUntil: 0,
    presenceTimer: null,
    resyncPollTimer: null,
    lastAlertedTurn: '',
    audioContext: null,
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

  // ---------------------------------------------------------------------------
  // Local-first rooms
  // ---------------------------------------------------------------------------
  // Rooms are deliberately local: display names and room metadata live in
  // localStorage, while live changes are relayed between tabs with a
  // BroadcastChannel. No draft picks are ever written to storage.

  function safeStorageGet(key) {
    try { return window.localStorage.getItem(key); } catch { return null; }
  }

  function safeStorageSet(key, value) {
    try { window.localStorage.setItem(key, value); return true; } catch { return false; }
  }

  function safeStorageRemove(key) {
    try { window.localStorage.removeItem(key); } catch { /* storage unavailable */ }
  }

  function safeSessionGet(key) {
    try { return window.sessionStorage.getItem(key); } catch { return null; }
  }

  function safeSessionSet(key, value) {
    try { window.sessionStorage.setItem(key, value); return true; } catch { return false; }
  }

  function createClientId() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID();
    }
    return `client-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  }

  function getClientId() {
    if (!state.myClientId) {
      let id = safeSessionGet(CLIENT_ID_KEY);
      if (!id) {
        id = createClientId();
        safeSessionSet(CLIENT_ID_KEY, id);
      }
      state.myClientId = id;
    }
    return state.myClientId;
  }

  // Rooms persist in localStorage, but the host's clientId lives in
  // sessionStorage and is regenerated on every new browser session. To keep the
  // room's creator in control across sessions, each room carries a host token
  // written to localStorage. A tab that holds the token is the host; every
  // other browser (or a fresh session without the token) joins as a guest.
  function createHostToken() {
    if (window.crypto && typeof window.crypto.getRandomValues === 'function') {
      const bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
    }
    return `tok-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  }

  function getHostToken(roomId) {
    return safeStorageGet(STORAGE_KEYS.hostToken(roomId));
  }

  function setHostToken(roomId, token) {
    safeStorageSet(STORAGE_KEYS.hostToken(roomId), token);
  }

  function normalizeDisplayName(value) {
    return String(value || '').replace(/\s+/g, ' ').trim().slice(0, MAX_DISPLAY_NAME);
  }

  function readDisplayName() {
    return normalizeDisplayName(safeStorageGet(STORAGE_KEYS.displayName));
  }

  function writeDisplayName(name) {
    safeStorageSet(STORAGE_KEYS.displayName, name);
  }

  // When no display name has been chosen, fall back to "Player <N>". The
  // number is generated once per browser and stored in localStorage so the
  // fallback stays stable across sessions instead of changing every reload.
  function getPlayerNumber() {
    const stored = safeStorageGet(STORAGE_KEYS.playerNumber);
    const parsed = Number.parseInt(stored, 10);
    if (Number.isFinite(parsed) && parsed >= 1) return parsed;
    const generated = Math.floor(Math.random() * 9999) + 1;
    safeStorageSet(STORAGE_KEYS.playerNumber, String(generated));
    return generated;
  }

  function defaultDisplayName() {
    return `Player ${getPlayerNumber()}`;
  }

  async function hashRoomPassword(value) {
    const password = String(value || '');
    if (!password) return '';
    if (!window.crypto || !window.crypto.subtle || typeof TextEncoder === 'undefined') return '';
    const bytes = new TextEncoder().encode(password);
    const digest = await window.crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest)).map(byte => byte.toString(16).padStart(2, '0')).join('');
  }

  function updatePlayerNameUi() {
    const stored = state.displayName || readDisplayName();
    // No chosen name yet: show the assumed "Player <N>" so the UI never
    // reads "No display name yet" — the numeric suffix is stable per browser.
    const name = normalizeDisplayName(stored) || defaultDisplayName();
    state.displayName = name;
    if (elements.playerNameDisplay) {
      elements.playerNameDisplay.textContent = `Playing as ${name}`;
    }
    if (elements.changeNameButton) elements.changeNameButton.disabled = false;
  }

  function promptDisplayName() {
    if (typeof elements.nameDialog.showModal !== 'function') {
      const value = normalizeDisplayName(window.prompt('Choose a display name for this browser:'));
      if (value) {
        state.displayName = value;
        writeDisplayName(value);
        updatePlayerNameUi();
      }
      return Promise.resolve(value);
    }
    return new Promise((resolve) => {
      state.namePromptResolve = resolve;
      elements.nameError.textContent = '';
      elements.displayNameInput.value = '';
      elements.nameDialog.showModal();
      window.setTimeout(() => elements.displayNameInput.focus(), 0);
    });
  }

  function ensureDisplayName() {
    const existing = readDisplayName();
    if (existing) {
      state.displayName = existing;
      return Promise.resolve(existing);
    }
    // No name chosen yet: assume "Player <N>" instead of blocking on a
    // prompt. The change-name button still lets the user pick a real name.
    const fallback = defaultDisplayName();
    state.displayName = fallback;
    return Promise.resolve(fallback);
  }

  function resolveNamePrompt(value) {
    const resolve = state.namePromptResolve;
    state.namePromptResolve = null;
    if (elements.nameDialog && elements.nameDialog.open) elements.nameDialog.close();
    if (resolve) resolve(value || '');
  }

  function submitDisplayName(raw) {
    const name = normalizeDisplayName(raw);
    if (!name) {
      elements.nameError.textContent = 'Enter a display name before continuing.';
      return;
    }
    state.displayName = name;
    writeDisplayName(name);
    resolveNamePrompt(name);
    updatePlayerNameUi();
  }

  function roomSeatCounts(room) {
    const counts = { human: 0, ai: 0, off: 0 };
    for (const seat of room?.seats || []) {
      if (counts[seat.state] == null) counts[seat.state] = 0;
      counts[seat.state] += 1;
    }
    return counts;
  }

  function roomIsFull(room) {
    return Boolean(room) && room.seats.length > 0
      && room.seats.every(seat => seat.state === 'human' || seat.state === 'ai');
  }

  function isHost(room) {
    if (!room) return false;
    if (room.hostId === getClientId()) return true;
    // A returning creator: the room persists in localStorage but the
    // sessionStorage clientId is gone, so recognize the host token instead.
    if (room.id && getHostToken(room.id) === room.hostToken) return true;
    // Relay rooms: the host's Firebase uid identifies them across sessions.
    if (state.remote && !state.remote.localOnly && room.hostUid && room.hostUid === state.remote.uid) return true;
    return false;
  }

  function roomSeatAt(room, index) {
    return room && room.seats[index] ? room.seats[index] : null;
  }

  function roomSeatLabel(room, index) {
    const seat = roomSeatAt(room, index);
    if (!seat) return `Seat ${index + 1}`;
    if (seat.state === 'ai') return `AI seat ${index + 1}`;
    if (seat.state === 'human' && seat.name) return `${seat.name} · seat ${index + 1}`;
    if (seat.state === 'human') return `Open human seat ${index + 1}`;
    return `Seat ${index + 1}`;
  }

  function roomMaxSeats() {
    if (!state.pool.length) return 0;
    const picks = Math.max(1, picksPerPlayer());
    const cubeMax = Math.floor(state.pool.length / picks);
    const uiCeiling = state.rulesetMaxPlayers ?? 10;
    return Math.max(0, Math.min(cubeMax, uiCeiling));
  }

  const ROOM_CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

  function generateRoomCode() {
    const values = new Uint32Array(8);
    if (window.crypto && typeof window.crypto.getRandomValues === 'function') {
      window.crypto.getRandomValues(values);
    } else {
      for (let index = 0; index < values.length; index += 1) {
        values[index] = Math.floor(Math.random() * ROOM_CODE_ALPHABET.length);
      }
    }
    let code = '';
    for (let index = 0; index < values.length; index += 1) {
      code += ROOM_CODE_ALPHABET[values[index] % ROOM_CODE_ALPHABET.length];
    }
    return code;
  }

  function normalizeRoomName(value) {
    return String(value || '').replace(/\s+/g, ' ').trim().slice(0, 40);
  }

  function normalizeRoom(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const seats = Array.isArray(raw.seats) ? raw.seats.filter(Boolean).map(seat => ({
      state: ROOM_STATES.includes(seat?.state) ? seat.state : 'off',
      name: normalizeDisplayName(seat?.name),
      clientId: String(seat?.clientId || ''),
      uid: String(seat?.uid || ''),
    })) : [];
    const config = raw.config && typeof raw.config === 'object' ? raw.config : {};
    const seed = config.seed == null || config.seed === '' ? null : Number(config.seed);
    const room = {
      id: String(raw.id || ''),
      code: String(raw.code || '').slice(0, 12),
      name: normalizeRoomName(raw.name),
      password: String(raw.password || '').slice(0, 32),
      passwordHash: String(raw.passwordHash || ''),
      hostId: String(raw.hostId || ''),
      hostToken: String(raw.hostToken || ''),
      hostUid: String(raw.hostUid || ''),
      hostName: normalizeDisplayName(raw.hostName),
      createdAt: Number(raw.createdAt) || Date.now(),
      updatedAt: Number(raw.updatedAt) || Number(raw.createdAt) || Date.now(),
      config: {
        preset: String(config.preset || ''),
        ruleset: String(config.ruleset || FALLBACK_RULESET.name),
        packSize: clampDraftInt(config.packSize, FALLBACK_RULESET.packSize, 1, 20),
        numPacks: clampDraftInt(config.numPacks, FALLBACK_RULESET.numPacks, 1, 12),
        fillTokens: config.fillTokens !== false,
        seed: Number.isFinite(seed) ? seed : null,
        asDesigned: Boolean(config.asDesigned),
      },
      maxSeats: Math.max(0, Number(raw.maxSeats) || 0),
      seats,
      members: raw.members && typeof raw.members === 'object' ? raw.members : {},
      status: ['lobby', 'draft', 'finished'].includes(raw.status) ? raw.status : 'lobby',
      version: Number(raw.version) || 1,
    };
    if (!room.id) room.id = `room-${room.code || Date.now().toString(36)}`;
    if (!room.code) room.code = generateRoomCode();
    if (!room.name) room.name = `Room ${room.code}`;
    if (!room.hostName) {
      const hostSeat = room.seats.find(seat => seat.clientId === room.hostId);
      room.hostName = hostSeat?.name || 'Host';
    }
    return room;
  }

  function loadRooms() {
    const raw = safeStorageGet(STORAGE_KEYS.rooms);
    if (!raw) return [];
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.map(normalizeRoom).filter(Boolean) : [];
    } catch {
      return [];
    }
  }

  function persistRooms() {
    safeStorageSet(STORAGE_KEYS.rooms, JSON.stringify(state.rooms));
  }

  function findRoom(roomId) {
    return state.rooms.find(room => room.id === roomId) || null;
  }

  function roomCodeFor(roomId) {
    const room = state.rooms.find(item => item.id === roomId);
    return room ? room.code : '';
  }

  function roomConfigSummary(room) {
    const config = room?.config || FALLBACK_RULESET;
    const presetLabel = state.presetCatalog.get(config.preset)?.displayName || config.preset || 'Cube';
    const rulesetLabel = state.rulesetCatalog.get(config.ruleset)?.displayName || config.ruleset;
    const seedLabel = config.seed == null ? 'random seed' : `seed ${config.seed}`;
    return `${presetLabel} · ${rulesetLabel} · ${config.numPacks} packs × ${config.packSize} · `
      + `${config.fillTokens ? 'token filler on' : 'token filler off'} · ${seedLabel}`;
  }

  function currentDraftConfig() {
    const typedSeed = elements.seed.value.trim();
    return {
      preset: state.preset,
      ruleset: state.ruleset,
      packSize: state.packSize,
      numPacks: state.numPacks,
      fillTokens: state.fillTokens,
      seed: typedSeed ? Number.parseInt(typedSeed, 10) || null : null,
      asDesigned: Boolean(state.asDesignedAvailable && elements.asDesignedToggle.checked),
    };
  }

  function formatRoomTime(timestamp) {
    try {
      return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(timestamp));
    } catch {
      return new Date(timestamp).toLocaleString();
    }
  }

  function setLobbyNotice(text, tone = '') {
    setNotice(elements.lobbyNotice, text, tone);
  }

  function postRoomMessage(message) {
    const payload = { ...message, clientId: message.clientId || getClientId() };
    let delivered = false;
    if (state.roomChannel) {
      try {
        state.roomChannel.postMessage({ ...payload, sender: getClientId() });
        delivered = true;
      } catch { /* local channel unavailable */ }
    }
    if (state.remote && !state.remote.localOnly && payload.type !== 'rooms' && payload.type !== 'rooms-request') {
      const roomId = payload.roomId || payload.room?.id || (state.activeRoom && state.activeRoom.id);
      const code = payload.room && payload.room.code ? payload.room.code : roomCodeFor(roomId);
      if (code && typeof state.remote.send === 'function') {
        try {
          const remotePayload = payload.room ? { ...payload, room: { ...payload.room, password: '' } } : payload;
          delivered = state.remote.send(code, remotePayload) || delivered;
        } catch { /* relay unavailable */ }
      }
    }
    return delivered;
  }

  function broadcastRoom(room) {
    // The host token is a local-browser credential: strip it before relaying
    // or broadcasting so other devices cannot claim host from the room data.
    const publicRoom = { ...room };
    delete publicRoom.hostToken;
    postRoomMessage({ type: 'room-upsert', room: publicRoom });
    if (state.remote && !state.remote.localOnly && isHost(room) && typeof state.remote.writeRoom === 'function') {
      try { state.remote.writeRoom(publicRoom); } catch { /* relay unavailable */ }
    }
  }

  function broadcastRooms() {
    postRoomMessage({ type: 'rooms', rooms: state.rooms });
  }

  function setupRoomChannel() {
    if (typeof window.BroadcastChannel !== 'function') return;
    try {
      state.roomChannel = new BroadcastChannel(ROOM_CHANNEL_NAME);
      state.roomChannel.addEventListener('message', (event) => handleRoomMessage(event.data));
    } catch {
      state.roomChannel = null;
    }
  }

  function handleRoomMessage(message) {
    if (!message || typeof message !== 'object') return;
    if (message.clientId === getClientId() || message.sender === getClientId()) return;
    if (state.remote && state.remote.uid && message.sender === state.remote.uid) return;
    switch (message.type) {
      case 'rooms-request':
        broadcastRooms();
        break;
      case 'rooms':
        (Array.isArray(message.rooms) ? message.rooms : []).forEach(room => upsertRemoteRoom(room));
        renderLobby();
        break;
      case 'room-upsert':
        upsertRemoteRoom(message.room);
        break;
      case 'room-remove':
        removeRemoteRoom(message.roomId);
        break;
      case 'draft-start':
        handleDraftStart(message);
        break;
      case 'draft-event':
        handleDraftEvent(message);
        break;
      case 'pick-request':
        handlePickRequest(message);
        break;
      case 'presence': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
        const seatIndex = Number(message.seat);
        if (Number.isInteger(seatIndex)) state.presence[seatIndex] = Number(message.ts) || Date.now();
        break;
      }
      case 'resync-vote': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId || !state.draftSeats.length) return;
        const seatIndex = Number(message.seat);
        if (!Number.isInteger(seatIndex)) return;
        if (!state.resync || state.resync.seat !== seatIndex) {
          state.resync = {
            seat: seatIndex,
            votes: { wait: new Set(), replace: new Set() },
            deadline: Number(message.deadline) || (Date.now() + RESYNC_VOTE_MS),
            round: Number(message.round) || 1,
          };
        }
        if (message.decision === 'wait' || message.decision === 'replace') {
          state.resync.votes[message.decision].add(String(message.clientId || 'remote'));
        }
        if (isHost(state.activeRoom)) checkResyncMajority();
        renderDisconnectPanel();
        break;
      }
      case 'resync-resolved': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
        if (state.resync && state.resync.seat === Number(message.seat)) {
          state.resync = null;
          renderDisconnectPanel();
        }
        if (message.decision === 'replace') {
          state.disconnectSeat = null;
          if (isHost(state.activeRoom)) applyResyncReplace(Number(message.seat));
          renderDisconnectPanel();
        } else {
          // Wait: keep the seat marked away so the start-replacement-vote
          // button reappears after the shared cooldown.
          state.disconnectSeat = Number(message.seat);
          renderDisconnectPanel();
        }
        break;
      }
      case 'resync-pending': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId || !state.draftSeats.length) return;
        const seatIndex = Number(message.seat);
        if (!Number.isInteger(seatIndex)) return;
        if (!state.resync) {
          state.disconnectSeat = seatIndex;
          renderDisconnectPanel();
        }
        break;
      }
      case 'resync-pending-clear': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
        state.disconnectSeat = null;
        renderDisconnectPanel();
        break;
      }
      case 'resync-cooldown': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
        state.resyncVoteCooldownUntil = Number(message.until) || 0;
        renderDisconnectPanel();
        break;
      }
      case 'resync-clear': {
        if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
        if (state.resync) {
          state.resync = null;
          renderDisconnectPanel();
        }
        break;
      }
      case 'leave':
        handleLeaveMessage(message);
        break;
      case 'join-approved':
        if (message.uid && state.remote && state.remote.uid === message.uid) activateRoomByCode(message.roomId);
        break;
      case 'join-declined':
        if (message.uid && state.remote && state.remote.uid === message.uid) {
          setLobbyNotice('The host declined the join request.', 'error');
        }
        break;
      default:
        break;
    }
  }

  function handleRemoteRoom(roomId, raw) {
    if (!raw) {
      const room = state.rooms.find(item => item.code === roomId) || state.rooms.find(item => item.id === roomId);
      if (room) removeRoom(room.id);
      else removeRemoteRoom(roomId);
      return;
    }
    upsertRemoteRoom(raw);
  }

  function upsertRemoteRoom(raw) {
    const room = normalizeRoom(raw);
    if (!room) return;
    const index = state.rooms.findIndex(item => item.id === room.id);
    if (index >= 0) {
      // Remote syncs strip the host token (it is a local credential); keep
      // the token the host already holds so they stay in control.
      if (!room.hostToken) room.hostToken = state.rooms[index].hostToken;
      state.rooms[index] = room;
    } else state.rooms.push(room);
    persistRooms();
    const uid = state.remote && state.remote.uid;
    if (state.activeRoom && state.activeRoom.id === room.id) {
      state.activeRoom = room;
      state.mySeat = room.seats.findIndex(seat => (uid && seat.uid === uid) || seat.clientId === getClientId());
    } else if (!state.activeRoom && uid && room.members && room.members[uid]) {
      activateRoom(room);
      return;
    }
    renderLobby();
  }

  function removeRemoteRoom(roomId) {
    const index = state.rooms.findIndex(room => room.id === roomId);
    if (index >= 0) state.rooms.splice(index, 1);
    persistRooms();
    if (state.activeRoom && state.activeRoom.id === roomId) {
      state.activeRoom = null;
      state.mySeat = -1;
    }
    syncRemoteRoom(state.activeRoom);
    renderLobby();
  }

  function removeRoom(roomId) {
    const room = findRoom(roomId);
    const index = state.rooms.findIndex(item => item.id === roomId);
    if (index >= 0) state.rooms.splice(index, 1);
    persistRooms();
    safeStorageRemove(STORAGE_KEYS.hostToken(roomId));
    postRoomMessage({ type: 'room-remove', roomId });
    if (state.remote && !state.remote.localOnly && room && isHost(room) && typeof state.remote.deleteRoom === 'function') {
      try { state.remote.deleteRoom(room.code || roomId); } catch { /* relay unavailable */ }
    }
    if (state.activeRoom && state.activeRoom.id === roomId) {
      state.activeRoom = null;
      state.mySeat = -1;
    }
    syncRemoteRoom(state.activeRoom);
    renderLobby();
  }

  /* Auto-delete rooms where every human player has left, regardless of
   * state. A room with only AI (or empty) seats has no one to draft with, so
   * it is removed from the list and storage. The host tab runs this after any
   * seat change; other tabs pick the deletion up through the room channel. */
  function pruneEmptyRooms() {
    const empty = state.rooms.filter(room => !room.seats.some(seat => seat.state === 'human'));
    if (!empty.length) return;
    for (const room of empty) {
      const index = state.rooms.findIndex(item => item.id === room.id);
      if (index < 0) continue;
      state.rooms.splice(index, 1);
      postRoomMessage({ type: 'room-remove', roomId: room.id });
      if (state.remote && !state.remote.localOnly && isHost(room) && typeof state.remote.deleteRoom === 'function') {
        try { state.remote.deleteRoom(room.code || room.id); } catch { /* relay unavailable */ }
      }
      if (state.activeRoom && state.activeRoom.id === room.id) {
        state.activeRoom = null;
        state.mySeat = -1;
      }
    }
    if (!state.activeRoom) syncRemoteRoom(null);
    persistRooms();
    renderLobby();
  }

  function requestJoinRoom(roomId) {
    const room = findRoom(roomId);
    if (!room) {
      setLobbyNotice('That room no longer exists.', 'error');
      return;
    }
    if (room.status !== 'lobby') {
      setLobbyNotice('That room is no longer accepting players.', 'error');
      return;
    }
    if (!room.password) {
      joinRoom(roomId, '');
      return;
    }
    state.pendingJoinRoomId = roomId;
    elements.passwordRoomName.textContent = `${room.name || 'This room'} is password protected.`;
    elements.passwordError.textContent = '';
    elements.passwordEntry.value = '';
    if (typeof elements.passwordDialog.showModal === 'function') {
      elements.passwordDialog.showModal();
      window.setTimeout(() => elements.passwordEntry.focus(), 0);
    } else {
      const value = window.prompt(`Enter the password for ${room.name || 'this room'}:`);
      if (value != null) submitPassword(value);
    }
  }

  function closePasswordDialog() {
    if (elements.passwordDialog && elements.passwordDialog.open) elements.passwordDialog.close();
  }

  function submitPassword(value) {
    const roomId = state.pendingJoinRoomId;
    const room = findRoom(roomId);
    if (!room) {
      state.pendingJoinRoomId = '';
      closePasswordDialog();
      setLobbyNotice('That room no longer exists.', 'error');
      return;
    }
    if (room.password && room.password !== String(value || '')) {
      elements.passwordError.textContent = 'That password does not match.';
      return;
    }
    state.pendingJoinRoomId = '';
    closePasswordDialog();
    joinRoom(roomId, value);
  }

  async function joinRoom(roomId, password) {
    const room = findRoom(roomId);
    if (!room) {
      setLobbyNotice('That room no longer exists.', 'error');
      return;
    }
    if (room.status !== 'lobby') {
      setLobbyNotice('That room is no longer accepting players.', 'error');
      return;
    }
    if (room.password && room.password !== String(password || '')) {
      setLobbyNotice('That password does not match.', 'error');
      return;
    }
    const name = await ensureDisplayName();
    if (!name) return;
    state.displayName = name;
    // A returning creator holds the host token: reclaim the host seat instead
    // of joining as a guest.
    if (reclaimHostSeat(room)) {
      state.activeRoom = room;
      state.mySeat = 0;
      switchTab('lobby-view');
      renderLobby();
      setLobbyNotice(`Rejoined ${room.name || 'the room'} as host.`, 'good');
      return;
    }
    const maxSeats = room.maxSeats || roomMaxSeats();
    let seatIndex = room.seats.findIndex(seat => seat.state === 'human' && !seat.clientId && !seat.name);
    if (seatIndex < 0) seatIndex = room.seats.findIndex(seat => seat.state === 'off');
    if (seatIndex < 0) {
      if (room.seats.length >= maxSeats) {
        setLobbyNotice('This room is full. Ask the host to add a seat.', 'error');
        return;
      }
      seatIndex = room.seats.length;
      room.seats.push({ state: 'off', name: '', clientId: '', uid: '' });
    }
    const uid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    room.seats[seatIndex] = { state: 'human', name, clientId: getClientId(), uid };
    if (uid) {
      room.members = room.members || {};
      room.members[uid] = { seat: seatIndex, name, joinedAt: Date.now() };
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    state.activeRoom = room;
    state.mySeat = seatIndex;
    state.displayName = name;
    switchTab('lobby-view');
    renderLobby();
    setLobbyNotice(`Joined ${room.name || 'the room'}.`, 'good');
  }

  function activateRoomByCode(code) {
    const room = state.rooms.find(item => item.code === code) || state.rooms.find(item => item.id === code);
    if (!room) return;
    activateRoom(room);
  }

  /* A returning room creator holds the host token but their original
   * sessionStorage clientId is gone. Re-seat them in the host seat (seat 0)
   * with the current clientId so they keep control of the room. */
  function reclaimHostSeat(room) {
    if (!isHost(room) || room.status !== 'lobby') return false;
    const uid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    const seat = room.seats[0];
    if (!seat) return false;
    const alreadySeated = (uid && seat.uid === uid) || seat.clientId === getClientId();
    if (alreadySeated) return false;
    seat.state = 'human';
    seat.name = state.displayName || seat.name || 'Host';
    seat.clientId = getClientId();
    seat.uid = uid;
    room.hostId = getClientId();
    room.hostName = seat.name;
    if (uid) {
      room.members = room.members || {};
      room.members[uid] = { seat: 0, name: seat.name, joinedAt: Date.now() };
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    return true;
  }

  function activateRoom(room) {
    state.activeRoom = room;
    const uid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    state.mySeat = room.seats.findIndex(seat => (uid && seat.uid === uid) || seat.clientId === getClientId());
    if (state.mySeat < 0 && room.members && room.members[uid]) {
      state.mySeat = Number(room.members[uid].seat) || 0;
    }
    if (state.mySeat < 0 && reclaimHostSeat(room)) {
      state.mySeat = 0;
    }
    syncRemoteRoom(room);
    renderLobby();
  }

  function handleRemoteJoinRequests(roomId, requests) {
    const list = Array.isArray(requests) ? requests : [];
    state.pendingJoins = list
      .filter(request => request && request.name)
      .map(request => ({ ...request, roomId }));
    renderLobby();
  }

  async function ensureRemote() {
    if (state.remote) return state.remote;
    if (!window.CubeForgeRealtime) return null;
    state.remote = await window.CubeForgeRealtime.init();
    if (state.remote && !state.remote.localOnly) {
      syncRemoteRoom(state.activeRoom);
    }
    return state.remote;
  }

  /* Attach exactly the relay subscriptions the active room needs: message
   * traffic for everyone, join-request polling for a host in a lobby. Any
   * subscription for another room is detached so a stale listener cannot
   * deliver another room's messages. */
  function syncRemoteRoom(room) {
    const remote = state.remote;
    if (!remote || remote.localOnly || !room) {
      if (remote && typeof remote.detachAll === 'function') {
        try { remote.detachAll(); } catch { /* relay unavailable */ }
      }
      state.remoteSubscriptionRoom = '';
      state.remoteJoinRequestsRoom = '';
      return;
    }
    const roomKey = room.code || room.id;
    // Guard every relay call: a missing or failing method must never throw and
    // abort renderActiveRoom (which would leave the seat grid and Start button
    // un-rendered). The relay is best-effort transport, not load-bearing.
    const safe = (fn, ...args) => {
      if (typeof fn === 'function') {
        try { fn(...args); } catch { /* relay unavailable */ }
      }
    };
    if (state.remoteSubscriptionRoom && state.remoteSubscriptionRoom !== roomKey) {
      safe(remote.unlisten, state.remoteSubscriptionRoom);
      safe(remote.unsubscribeRoom, state.remoteSubscriptionRoom);
      safe(remote.unlistenJoinRequests, state.remoteSubscriptionRoom);
    }
    // Only (re)subscribe when the room actually changes. Firebase fires the
    // 'value' listener immediately on attach; re-attaching on every
    // renderActiveRoom would re-trigger handleRemoteRoom -> renderLobby ->
    // renderActiveRoom -> syncRemoteRoom in a tight loop that freezes the page.
    if (state.remoteSubscriptionRoom !== roomKey) {
      state.remoteSubscriptionRoom = roomKey;
      safe(remote.listen, roomKey, handleRoomMessage);
      safe(remote.subscribeRoom, roomKey, handleRemoteRoom);
    }
    // Join-request polling is host-in-lobby only. Guard it the same way: the
    // listener fires immediately on attach, and handleRemoteJoinRequests calls
    // renderLobby, so re-attaching every render would loop the page.
    const wantJoinRequests = isHost(room) && room.status === 'lobby'
      && typeof remote.listenJoinRequests === 'function';
    if (wantJoinRequests && state.remoteJoinRequestsRoom !== roomKey) {
      state.remoteJoinRequestsRoom = roomKey;
      safe(remote.listenJoinRequests, roomKey, handleRemoteJoinRequests);
    } else if (!wantJoinRequests && state.remoteJoinRequestsRoom) {
      safe(remote.unlistenJoinRequests, state.remoteJoinRequestsRoom);
      state.remoteJoinRequestsRoom = '';
    }
  }

  function approveJoin(uid) {
    const room = state.activeRoom;
    const request = state.pendingJoins.find(item => item.uid === uid);
    if (!room || !isHost(room) || room.status !== 'lobby' || !request) return;
    if (room.passwordHash && request.passwordHash !== room.passwordHash) {
      postRoomMessage({ type: 'join-declined', roomId: room.id, uid });
      if (state.remote && typeof state.remote.removeJoinRequest === 'function') {
        try { state.remote.removeJoinRequest(room.code, uid); } catch { /* relay unavailable */ }
      }
      state.pendingJoins = state.pendingJoins.filter(item => item.uid !== uid);
      setLobbyNotice('That password did not match the room.', 'error');
      renderLobby();
      return;
    }
    const maxSeats = room.maxSeats || roomMaxSeats();
    let seatIndex = room.seats.findIndex(seat => seat.state === 'off');
    if (seatIndex < 0 && room.seats.length < maxSeats) seatIndex = room.seats.length;
    if (seatIndex < 0) {
      setLobbyNotice('This room is full.', 'error');
      postRoomMessage({ type: 'join-declined', roomId: room.id, uid });
      return;
    }
    const seat = { state: 'human', name: request.name, clientId: String(request.clientId || ''), uid };
    if (seatIndex < room.seats.length) room.seats[seatIndex] = seat;
    else room.seats.push(seat);
    if (uid) {
      room.members = room.members || {};
      room.members[uid] = { seat: seatIndex, name: seat.name, joinedAt: Date.now() };
    }
    room.updatedAt = Date.now();
    room.version += 1;
    state.pendingJoins = state.pendingJoins.filter(item => item.uid !== uid);
    persistRooms();
    broadcastRoom(room);
    postRoomMessage({ type: 'join-approved', roomId: room.id, uid, seat: seatIndex });
    if (state.remote && !state.remote.localOnly && typeof state.remote.removeJoinRequest === 'function') {
      try { state.remote.removeJoinRequest(room.code, uid); } catch { /* relay unavailable */ }
    }
    renderLobby();
    setLobbyNotice(`${seat.name || 'Player'} joined the room.`, 'good');
  }

  function declineJoin(uid) {
    const room = state.activeRoom;
    if (!room || !isHost(room)) return;
    state.pendingJoins = state.pendingJoins.filter(item => item.uid !== uid);
    postRoomMessage({ type: 'join-declined', roomId: room.id, uid });
    if (state.remote && !state.remote.localOnly && typeof state.remote.removeJoinRequest === 'function') {
      try { state.remote.removeJoinRequest(room.code, uid); } catch { /* relay unavailable */ }
    }
    renderLobby();
  }

  function handleLeaveMessage(message) {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.id !== message.roomId || !message.uid) return;
    const seat = room.seats.find(item => item.uid && item.uid === message.uid);
    if (!seat) return;
    seat.state = 'off';
    seat.name = '';
    seat.clientId = '';
    seat.uid = '';
    if (room.members) delete room.members[message.uid];
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    renderLobby();
    setLobbyNotice('A player left the room.', '');
  }

  async function createRoom() {
    if (!state.data || !state.pool.length) {
      setLobbyNotice('Load a cube before creating a room.', 'error');
      return;
    }
    const name = await ensureDisplayName();
    if (!name) return;
    syncShapeFromInputs();
    const maxSeats = roomMaxSeats();
    if (maxSeats < 2) {
      setLobbyNotice('This cube is too small for a room. Choose smaller packs or fewer picks.', 'error');
      return;
    }
    // Seat definition and assignments happen in the lobby, not at creation:
    // start the room with just the host seat and let the host add/configure
    // seats (AI / human / off) there before starting the draft.
    const code = generateRoomCode();
    const clientId = getClientId();
    const hostToken = createHostToken();
    const password = String(elements.roomPasswordInput.value || '').trim().slice(0, 32);
    const passwordHash = await hashRoomPassword(password);
    if (password && !passwordHash) {
      setLobbyNotice('Password hashing is unavailable in this browser, so the room will be created without a password.', 'error');
    }
    const hostUid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    const room = {
      id: `room-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
      code,
      name: normalizeRoomName(elements.roomNameInput.value) || `Room ${code}`,
      password,
      passwordHash,
      hostId: clientId,
      hostToken,
      hostUid,
      hostName: name,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      config: currentDraftConfig(),
      maxSeats,
      seats: [
        {
          // The host seat is always human and owned by the creating client.
          // Additional seats are added in the lobby.
          state: 'human',
          name,
          clientId,
          uid: hostUid,
        },
      ],
      members: hostUid ? { [hostUid]: { seat: 0, name, joinedAt: Date.now() } } : {},
      status: 'lobby',
      version: 1,
    };
    state.rooms.unshift(room);
    persistRooms();
    setHostToken(room.id, hostToken);
    broadcastRoom(room);
    state.activeRoom = room;
    state.mySeat = 0;
    state.displayName = name;
    elements.roomNameInput.value = '';
    elements.roomPasswordInput.value = '';
    switchTab('lobby-view');
    renderLobby();
    // No success notice: the lobby UI already reflects the new room (code
    // chip, room list, active-room panel), so a "room created" message is
    // redundant. Only surface a genuine failure — a room that could not be
    // synced to the cloud relay and so stays local-only.
    if (state.remote && state.remote.error) {
      setLobbyNotice(`Room ${room.code} created, but the cloud relay is unavailable (${state.remote.error.message}) — this room stays local-only until the relay is fixed.`, 'error');
    }
  }

  function leaveRoom() {
    const room = state.activeRoom;
    if (!room) return;
    if (room.status === 'draft') {
      setLobbyNotice('Seats are locked while a draft is running. Finish or reload the page to leave.', 'error');
      return;
    }
    const wasHost = isHost(room);
    const uid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    const seat = room.seats.find(item => (uid && item.uid === uid) || item.clientId === getClientId());
    if (seat) {
      seat.state = 'off';
      seat.name = '';
      seat.clientId = '';
      seat.uid = '';
    }
    if (uid && room.members && room.members[uid]) delete room.members[uid];
    if (room && !isHost(room) && state.remote && !state.remote.localOnly) {
      postRoomMessage({ type: 'leave', roomId: room.id, uid });
    }
    if (wasHost) {
      const nextHost = room.seats.find(item => item.state === 'human' && item.clientId);
      if (nextHost) {
        room.hostId = nextHost.clientId;
        room.hostUid = nextHost.uid || '';
        room.hostName = nextHost.name;
      } else {
        removeRoom(room.id);
        state.activeRoom = null;
        state.mySeat = -1;
        clearDraftState();
        renderLobby();
        return;
      }
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    state.activeRoom = room;
    state.mySeat = -1;
    clearDraftState();
    setShapeControlsDisabled(false);
    syncRemoteRoom(state.activeRoom);
    renderLobby();
    setLobbyNotice(wasHost ? 'You left the room; hosting passed to another player.' : 'You left the room.', '');
  }

  function setSeatState(seatIndex, nextState) {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.status !== 'lobby') return;
    const seat = roomSeatAt(room, seatIndex);
    if (!seat || !ROOM_STATES.includes(nextState)) return;
    // The host seat is always human: the host runs the table and cannot be
    // swapped to Off or AI mid-room.
    if (seatIndex === 0 && isHost(room) && nextState !== 'human') {
      setLobbyNotice('The host seat cannot be changed.', 'error');
      return;
    }
    if (seat.clientId && nextState !== 'human' && !window.confirm(`Remove ${seat.name || 'this player'} from the seat?`)) {
      return;
    }
    seat.state = nextState;
    if (nextState !== 'human') {
      seat.name = '';
      seat.clientId = '';
      if (seat.uid && room.members) delete room.members[seat.uid];
      seat.uid = '';
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    renderLobby();
  }

  function changeSeatCount(delta) {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.status !== 'lobby') return;
    const current = room.seats.length;
    const max = Math.max(current, Number(room.maxSeats) || 0);
    const next = Math.min(max, Math.max(2, current + delta));
    if (next === current) return;
    if (next < current) {
      const removeIndices = [];
      for (let index = current - 1; index >= 0 && removeIndices.length < current - next; index -= 1) {
        if (room.seats[index].state === 'off') removeIndices.push(index);
      }
      for (let index = current - 1; index >= 0 && removeIndices.length < current - next; index -= 1) {
        if (!removeIndices.includes(index)) removeIndices.push(index);
      }
      const removesPlayer = removeIndices.some(index => room.seats[index].clientId);
      if (removesPlayer && !window.confirm('Removing a seat will disconnect the player in it. Continue?')) return;
      for (const index of removeIndices.sort((left, right) => right - left)) {
        const removed = room.seats[index];
        if (removed && removed.uid && room.members) delete room.members[removed.uid];
        room.seats.splice(index, 1);
      }
    } else {
      // Newly added seats start as AI bots so the room can start without a
      // manual step per seat; the host can switch any seat to human/off.
      while (room.seats.length < next) room.seats.push({ state: 'ai', name: '', clientId: '', uid: '' });
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    renderLobby();
  }

  /* One-click helper: set every non-host seat to AI so the host can start the
   * draft without configuring each seat manually. Seated players are removed,
   * so confirm first when any seat holds a real player. */
  function fillSeatsWithAi() {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.status !== 'lobby') return;
    const seatedPlayers = room.seats.filter((seat, index) => index > 0 && seat.clientId);
    if (seatedPlayers.length && !window.confirm('Fill all seats with AI? This removes the players currently in those seats.')) {
      return;
    }
    room.seats.forEach((seat, index) => {
      if (index === 0) return;
      seat.state = 'ai';
      seat.name = '';
      seat.clientId = '';
      if (seat.uid && room.members) delete room.members[seat.uid];
      seat.uid = '';
    });
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    renderLobby();
    setLobbyNotice('All seats are set to AI. Ready to start the draft.', 'good');
  }

  /* Collapse a lobby panel to its heading, toggling the panel body and the
   * toggle button's expanded state. */
  function toggleCollapse(panel, button) {
    if (!panel || !button) return;
    const collapsed = panel.classList.toggle('collapsed');
    button.setAttribute('aria-expanded', String(!collapsed));
    button.textContent = collapsed ? 'Expand' : 'Collapse';
  }

  /* Seat definition and assignments live in the lobby, not in the creation
   * panel: the creation button is only gated by whether the loaded cube can
   * support a room at all. The host adds and configures seats after creating. */
  function updateRoomCreationAvailability() {
    if (!elements.createRoom) return;
    elements.createRoom.disabled = roomMaxSeats() < 2;
  }

  function updateRoomCreationSummary() {
    if (elements.roomConfigSummaryNew) {
      elements.roomConfigSummaryNew.textContent = roomConfigSummary({ config: currentDraftConfig() });
    }
  }

  function renderRoomList() {
    pruneEmptyRooms();
    const openRooms = state.rooms
      .filter(room => room.status === 'lobby')
      .sort((left, right) => right.updatedAt - left.updatedAt);
    if (elements.roomListCount) elements.roomListCount.textContent = String(openRooms.length);
    if (!elements.roomList) return;
    elements.roomList.replaceChildren();
    if (!openRooms.length) {
      const empty = document.createElement('p');
      empty.className = 'empty-copy';
      empty.textContent = 'No open rooms at the moment. Create one to play!';
      elements.roomList.append(empty);
      return;
    }
    for (const room of openRooms) {
      const counts = roomSeatCounts(room);
      const card = document.createElement('article');
      card.className = 'room-card';
      const header = document.createElement('div');
      header.className = 'room-card-head';
      const title = document.createElement('h4');
      title.textContent = room.name || `Room ${room.code}`;
      const meta = document.createElement('p');
      meta.className = 'room-card-meta';
      meta.textContent = `${room.code} · host ${room.hostName || 'player'}${room.password ? ' · password protected' : ''}`;
      header.append(title, meta);
      const summary = document.createElement('p');
      summary.className = 'room-card-summary';
      summary.textContent = `${room.seats.length} seats · ${counts.human} human · ${counts.ai} AI · ${counts.off} open`;
      const actions = document.createElement('div');
      actions.className = 'room-card-actions';
      const join = document.createElement('button');
      join.type = 'button';
      join.className = 'button button-primary';
      join.textContent = room.id === state.activeRoom?.id ? 'In this room' : 'Join room';
      const hasOpenSeat = counts.human > 0 && room.seats.some(seat => seat.state === 'human' && !seat.clientId && !seat.name)
        || counts.off > 0
        || room.seats.length < (room.maxSeats || roomMaxSeats());
      join.disabled = room.id === state.activeRoom?.id || !hasOpenSeat;
      join.addEventListener('click', () => requestJoinRoom(room.id));
      actions.append(join);
      card.append(header, summary, actions);
      elements.roomList.append(card);
    }
  }

  function renderSeatGrid(room) {
    if (!elements.seatGrid) return;
    elements.seatGrid.replaceChildren();
    room.seats.forEach((seat, index) => {
      const card = document.createElement('article');
      card.className = `seat-card seat-${seat.state}`;
      const head = document.createElement('div');
      head.className = 'seat-card-head';
      const number = document.createElement('span');
      number.className = 'seat-number';
      number.textContent = `Seat ${index + 1}`;
      head.append(number);
      if (index === 0 && isHost(room)) {
        head.append(makeSeatBadge('Host', 'seat-badge-host'));
      } else if (seat.clientId === getClientId()) {
        head.append(makeSeatBadge('You', 'seat-badge-you'));
      } else if (seat.state === 'ai') {
        head.append(makeSeatBadge('Bot', 'seat-badge-ai'));
      } else if (seat.state === 'human' && seat.name) {
        head.append(makeSeatBadge('Player', 'seat-badge-human'));
      } else if (seat.state === 'off') {
        head.append(makeSeatBadge('Empty', 'seat-badge-off'));
      }
      card.append(head);
      const select = document.createElement('select');
      select.className = 'seat-state-select';
      select.setAttribute('aria-label', `Seat ${index + 1} state`);
      for (const state of ROOM_STATES) {
        const option = document.createElement('option');
        option.value = state;
        option.textContent = state === 'off' ? 'Off' : state === 'ai' ? 'AI' : 'Human';
        select.append(option);
      }
      select.value = seat.state;
      const editable = isHost(room) && room.status === 'lobby'
        && !(index === 0 && isHost(room));
      select.disabled = !editable;
      select.addEventListener('change', () => setSeatState(index, select.value));
      card.append(select);
      const detail = document.createElement('p');
      detail.className = 'seat-detail';
      if (seat.state === 'human') {
        detail.textContent = seat.name ? `Player: ${seat.name}` : 'Open human seat — a player can join here';
      } else if (seat.state === 'ai') {
        detail.textContent = 'Bot seat — picks automatically';
      } else {
        detail.textContent = 'Not used in this draft';
      }
      if (index === 0 && isHost(room)) detail.textContent = 'Host seat — controls the room';
      card.append(detail);
      elements.seatGrid.append(card);
    });
  }

  function makeSeatBadge(text, className) {
    const badge = document.createElement('span');
    badge.className = `seat-badge ${className}`;
    badge.textContent = text;
    return badge;
  }

  function updateStartRoomButton(room) {
    if (!elements.startRoomDraft) return;
    const host = isHost(room);
    const off = room.seats.filter(seat => seat.state === 'off').length;
    const full = off === 0 && room.seats.length >= 2;
    const capacity = (room.maxSeats || roomMaxSeats()) >= room.seats.length;
    const canStart = host && room.status === 'lobby' && full && capacity;
    elements.startRoomDraft.disabled = !canStart;
    const seatControlLocked = !host || room.status !== 'lobby';
    if (elements.seatCountPlus) {
      elements.seatCountPlus.disabled = seatControlLocked || (room.maxSeats || roomMaxSeats()) <= room.seats.length;
    }
    if (elements.seatCountMinus) {
      elements.seatCountMinus.disabled = seatControlLocked || room.seats.length <= 2;
    }
    if (elements.fillSeatsAi) {
      elements.fillSeatsAi.disabled = seatControlLocked || room.seats.length < 2;
    }
    if (room.status === 'draft') {
      elements.startRoomHint.textContent = 'The draft is running; seats are locked.';
    } else if (room.status === 'finished') {
      elements.startRoomHint.textContent = 'This draft is complete. Leave the room to start another.';
    } else if (!host) {
      elements.startRoomHint.textContent = 'Waiting for the host to start the draft.';
    } else if (room.seats.length < 2) {
      elements.startRoomHint.textContent = 'A room needs at least two seats.';
    } else if (off > 0) {
      elements.startRoomHint.textContent = `${off} seat${off === 1 ? '' : 's'} still off. Set every seat to AI or human to start.`;
    } else if (!capacity) {
      elements.startRoomHint.textContent = 'This room has more seats than the cube can support.';
    } else {
      elements.startRoomHint.textContent = 'All seats are full. Ready to start.';
    }
  }

  function renderActiveRoom(room) {
    if (!room) return;
    if (elements.roomTitle) elements.roomTitle.textContent = room.name || `Room ${room.code}`;
    if (elements.roomCodeChip) elements.roomCodeChip.textContent = room.code;
    if (elements.roomHostChip) elements.roomHostChip.textContent = isHost(room) ? 'You are the host' : `Host · ${room.hostName || 'player'}`;
    if (elements.roomConfigSummary) elements.roomConfigSummary.textContent = roomConfigSummary(room);
    if (elements.roomPasswordStatus) {
      elements.roomPasswordStatus.textContent = (room.password || room.passwordHash) ? 'Password protected' : 'Open room';
    }
    if (elements.roomCreated) elements.roomCreated.textContent = `Created ${formatRoomTime(room.createdAt)}`;
    if (elements.roomStatus) {
      elements.roomStatus.textContent = room.status === 'lobby'
        ? 'Lobby open'
        : room.status === 'draft' ? 'Draft in progress' : 'Draft complete';
    }
    if (elements.seatCountValue) elements.seatCountValue.textContent = String(room.seats.length);
    if (elements.seatMaxValue) elements.seatMaxValue.textContent = String(room.maxSeats || roomMaxSeats());
    if (elements.seatHelper) {
      elements.seatHelper.textContent = isHost(room)
        ? 'Set each seat to Off, AI, or Human. The host runs the table.'
        : 'The host controls seat states.';
    }
    if (elements.copyRoomCode) elements.copyRoomCode.disabled = false;
    if (elements.leaveRoom) elements.leaveRoom.disabled = room.status === 'draft';
    syncRemoteRoom(room);
    renderSeatGrid(room);
    updateStartRoomButton(room);
  }

  function renderLobby() {
    const room = state.activeRoom;
    if (elements.activeRoomPanel) elements.activeRoomPanel.hidden = !room;
    if (elements.roomCreationPanel) elements.roomCreationPanel.hidden = Boolean(room);
    renderRoomList();
    if (room) renderActiveRoom(room);
    else updateRoomCreationAvailability();
    renderPendingJoins();
    updateRoomCreationSummary();
    updatePlayerNameUi();
    // Surface a cloud-relay permission/config error once, without clobbering
    // transient per-action notices on every re-render.
    const remote = state.remote;
    if (remote && !remote.localOnly && remote.error) {
      const message = `Cloud relay error: ${remote.error.message}`;
      if (state.remoteErrorShown !== message) {
        state.remoteErrorShown = message;
        setLobbyNotice(message, 'error');
      }
    } else {
      state.remoteErrorShown = '';
    }
  }

  function renderPendingJoins() {
    if (!elements.pendingJoins) return;
    elements.pendingJoins.replaceChildren();
    const room = state.activeRoom;
    const requests = room && isHost(room) && room.status === 'lobby' ? state.pendingJoins : [];
    if (!requests.length) {
      elements.pendingJoins.hidden = true;
      return;
    }
    elements.pendingJoins.hidden = false;
    for (const request of requests) {
      const row = document.createElement('div');
      row.className = 'pending-join';
      const name = document.createElement('strong');
      name.textContent = request.name || 'Player';
      const approve = document.createElement('button');
      approve.type = 'button';
      approve.className = 'button button-primary button-small';
      approve.textContent = 'Approve';
      approve.addEventListener('click', () => approveJoin(request.uid));
      const decline = document.createElement('button');
      decline.type = 'button';
      decline.className = 'button button-secondary button-small';
      decline.textContent = 'Decline';
      decline.addEventListener('click', () => declineJoin(request.uid));
      row.append(name, approve, decline);
      elements.pendingJoins.append(row);
    }
  }

  function openLobby() {
    switchTab('lobby-view');
    renderLobby();
    if (!state.activeRoom) window.setTimeout(() => elements.roomNameInput.focus(), 0);
  }

  function clearDraftState() {
    state.draftSeats = [];
    state.draftRoomId = '';
    state.draftCoordinatorId = '';
    state.draftConfig = null;
    state.players = [];
    state.botLogs = [];
    state.packs = [];
    state.playerCount = 0;
    state.round = 0;
    state.pick = 0;
    state.seatCursor = 0;
    state.finished = false;
    draftFinishedAnnounced = false;
    state.mySeat = -1;
    stopPresenceHeartbeat();
    stopResyncPolling();
    state.resync = null;
    state.disconnectSeat = null;
    state.resyncVoteCooldownUntil = 0;
    state.presence = {};
    state.packTiles = null;
    elements.disconnectPanel.hidden = true;
    if (elements.restartDraft) elements.restartDraft.hidden = true;
    elements.draftExports.hidden = true;
    elements.deckTab.hidden = true;
    elements.openDeckbuilder.hidden = true;
    elements.openDeckbuilder.disabled = true;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.packTitle.textContent = 'No draft in progress';
    elements.packCount.textContent = '—';
    elements.draftProgress.textContent = 'Start a draft to open your first pack.';
    elements.draftSeedFootnote.hidden = true;
    elements.draftSeedFootnote.textContent = '';
    elements.turnBanner.hidden = true;
    elements.draftSeatRoster.replaceChildren();
  }

  async function changeDisplayName() {
    const name = await promptDisplayName();
    if (!name) return;
    state.displayName = name;
    writeDisplayName(name);
    updatePlayerNameUi();
    const room = state.activeRoom;
    if (!room) return;
    if (isHost(room)) room.hostName = name;
    const seatIndex = state.mySeat;
    const seat = seatIndex >= 0 ? room.seats[seatIndex] : null;
    if (seat && seat.clientId === getClientId()) seat.name = name;
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    renderLobby();
  }

  async function copyRoomCode() {
    const room = state.activeRoom;
    if (!room) return;
    const text = `${room.name || 'CubeForge room'} · room code ${room.code}`;
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(text);
        setLobbyNotice(`Copied room code ${room.code}.`, 'good');
      } else {
        throw new Error('Clipboard unavailable');
      }
    } catch {
      setLobbyNotice(`Room code: ${room.code}`, '');
    }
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
    elements.preset.disabled = disabled;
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
    if (!state.players[localPlayerSeat()]?.length) {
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
    // Collapse empty notices so they do not leave a floating blank box.
    node.hidden = !text;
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
    // Seats are configured in the lobby; the cube-size ceiling is derived
    // from the loaded pool and ruleset and gates room creation.
    updateRoomCreationAvailability();
    return roomMaxSeats();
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
    state.rooms = loadRooms();
    state.displayName = readDisplayName();
    updatePlayerNameUi();
    // Restore the room this browser created (host token match) so the creator
    // keeps control after a reload, instead of having to rejoin as a guest.
    const ownRoom = state.rooms.find(room => room.status === 'lobby'
      && room.hostToken && getHostToken(room.id) === room.hostToken);
    if (ownRoom) {
      state.activeRoom = ownRoom;
      if (reclaimHostSeat(ownRoom)) state.mySeat = 0;
      else state.mySeat = ownRoom.seats.findIndex(seat => seat.clientId === getClientId());
    }
    setupRoomChannel();
    if (window.CubeForgeRealtime) {
      try {
        state.remote = await window.CubeForgeRealtime.init();
      } catch {
        state.remote = null;
      }
      if (state.remote && !state.remote.localOnly) {
        syncRemoteRoom(state.activeRoom);
      }
    }
    postRoomMessage({ type: 'rooms-request' });
    renderLobby();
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
      renderLobby();
    } catch (error) {
      setLobbyNotice(`Could not initialize the static Lab (${error.message}). Rebuild and serve the site over HTTP.`, 'error');
    }
    const initialView = viewFromHash();
    if (initialView) switchTab(initialView, { fromHash: true });
  }

  async function loadPreset(preset) {
    state.preset = preset;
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
      updatePlayerOptions();
      renderCubeContentsIfActive();
    } catch (error) {
      state.data = null;
      state.pool = [];
      state.giganticSupportPool = [];
      state.asDesignedAvailable = false;
      elements.assignmentModeField.hidden = true;
      elements.asDesignedToggle.checked = false;
      updateRulesetDisplays();
      setLobbyNotice(`Could not load the static card bundle (${error.message}). Serve the built site over HTTP and retry.`, 'error');
      renderCubeContentsIfActive();
    }
  }

  /* Rebuild the contents list only when the Contents view is visible. The
   * preset/ruleset dropdowns live in the lobby, and re-rendering hundreds of
   * card rows on every change froze the page; switchTab already renders the
   * contents when the view is opened, so this stays cheap elsewhere. */
  function renderCubeContentsIfActive() {
    if (elements.contentsView && elements.contentsView.classList.contains('active')) {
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

  function activeSeatIndex() {
    if (!state.playerCount) return 0;
    const direction = state.round % 2 === 0 ? 1 : -1;
    const cursor = Number.isFinite(state.seatCursor) ? state.seatCursor : 0;
    // The cursor already points at the next seat. Round 1 reverses the
    // direction, so its first pick starts from the last seat rather than
    // restarting at seat 1.
    const offset = direction === 1 ? 0 : state.playerCount - 1;
    return wrapIndex(cursor + offset, state.playerCount);
  }

  function seatStateAt(seatIndex) {
    return state.draftSeats[seatIndex]?.state || 'off';
  }

  function seatNameAt(seatIndex) {
    return state.draftSeats[seatIndex]?.name || '';
  }

  function hasOtherHumanClient() {
    const uid = state.remote && state.remote.uid;
    return state.draftSeats.some(seat => seat.state === 'human'
      && ((seat.clientId && seat.clientId !== getClientId())
        || (uid && seat.uid && seat.uid !== uid)));
  }

  function canPickForSeat(seatIndex) {
    if (!state.draftSeats.length || state.finished) return false;
    if (seatStateAt(seatIndex) !== 'human') return false;
    if (state.mySeat === seatIndex) return true;
    // A lone host can hot-seat empty human seats; once another player has
    // joined, each human seat is controlled by the tab that owns it.
    return isHost(state.activeRoom) && !hasOtherHumanClient();
  }

  function getCurrentPack() {
    const seat = activeSeatIndex();
    return state.packs[state.round * state.playerCount + seat];
  }

  function buildDraftPool(config) {
    const useAsDesigned = Boolean(config.asDesigned && state.data?.asDesignedAvailable);
    if (useAsDesigned) return state.pool.map(copyCard);
    const houses = state.data.housesInCube || [];
    const houseRng = mulberry32((config.seed ^ 0x9E3779B9) >>> 0);
    const enhancementRng = mulberry32((config.seed ^ 0xBF58476D) >>> 0);
    const houseEnhancementRng = mulberry32((config.seed ^ 0x94D049BB) >>> 0);
    const supportRng = mulberry32((config.seed ^ 0xD1B54A32) >>> 0);
    let draftPool = assignHouses(state.pool, houses, houseRng);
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
    if (state.giganticSupportPool.length && draftPool.some(card => card.isGigantic)) {
      draftPool = assignGiganticSupports(draftPool, state.giganticSupportPool, supportRng);
    }
    return draftPool;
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
    // The Draft tab is only offered once a room exists. With a draft already
    // running it jumps straight to it; otherwise it opens the lobby, where the
    // host starts the draft from the room controls.
    if (state.draftSeats.length && !state.finished) {
      switchTab('draft-view');
      return;
    }
    openLobby();
  }

  async function startRoomDraft() {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.status !== 'lobby') return;
    if (room.seats.length < 2) {
      setLobbyNotice('A room needs at least two seats.', 'error');
      return;
    }
    if (room.seats.some(seat => seat.state === 'off')) {
      setLobbyNotice('Set every seat to AI or human before starting.', 'error');
      return;
    }
    if (!room.maxSeats || room.maxSeats < room.seats.length) {
      setLobbyNotice('This room has more seats than the cube can support.', 'error');
      return;
    }
    // Human seats with no assigned player imply other people will join to take
    // them. Starting the draft with empty human seats leaves those seats unable
    // to deckbuild at the end, so confirm the host really intends to start now
    // rather than waiting for the rest of the table.
    const emptyHumanSeats = room.seats.filter(seat => seat.state === 'human' && !seat.clientId);
    if (emptyHumanSeats.length) {
      const count = emptyHumanSeats.length;
      const ok = window.confirm(
        `${count} human seat${count === 1 ? '' : 's'} have no player yet. ` +
        'Starting now means those seats cannot deckbuild at the end of the draft. ' +
        'Start the draft anyway?'
      );
      if (!ok) return;
    }
    const rawConfig = room.config || {};
    const config = {
      preset: rawConfig.preset || state.preset,
      ruleset: rawConfig.ruleset || state.ruleset,
      packSize: clampDraftInt(rawConfig.packSize, state.packSize, 1, 20),
      numPacks: clampDraftInt(rawConfig.numPacks, state.numPacks, 1, 12),
      fillTokens: rawConfig.fillTokens !== false,
      seed: rawConfig.seed == null ? null : Number(rawConfig.seed),
      asDesigned: Boolean(rawConfig.asDesigned),
    };
    if (!state.data || state.preset !== config.preset) {
      await loadPreset(config.preset);
    }
    if (!state.data || !state.pool.length) {
      setLobbyNotice('Could not load the selected cube for this room.', 'error');
      return;
    }
    state.packSize = config.packSize;
    state.numPacks = config.numPacks;
    state.fillTokens = config.fillTokens;
    state.ruleset = config.ruleset;
    elements.packSize.value = String(config.packSize);
    elements.numPacks.value = String(config.numPacks);
    elements.fillTokensToggle.checked = Boolean(config.fillTokens);
    const picks = picksPerPlayer();
    if (state.pool.length < room.seats.length * picks) {
      setLobbyNotice(`This preset has ${state.pool.length} draftable copies; ${room.seats.length} seats need ${room.seats.length * picks}.`, 'error');
      return;
    }
    const seed = config.seed == null ? Math.floor(Math.random() * 0xFFFFFFFF) : config.seed;
    state.seed = seed;
    state.rng = mulberry32(seed);
    state.draftSeats = room.seats.map(seat => ({ ...seat }));
    state.draftRoomId = room.id;
    state.draftCoordinatorId = room.hostId;
    state.draftConfig = { ...config, seed };
    state.playerCount = room.seats.length;
    state.players = Array.from({ length: state.playerCount }, () => []);
    state.botLogs = Array.from({ length: state.playerCount }, () => []);
    const uid = state.remote && !state.remote.localOnly ? state.remote.uid : '';
    state.mySeat = room.seats.findIndex(seat => (uid && seat.uid === uid) || seat.clientId === getClientId());
    state.round = 0;
    state.pick = 0;
    state.seatCursor = 0;
    state.finished = false;
    draftFinishedAnnounced = false;
    state.byHouse = new Map();
    state.eligibleHouses = [];
    state.houseSelections = new Set();
    state.cardSelections = new Map();
    state.slotLabels = new Map();
    state.currentDeck = null;
    state.sideboardCount = 0;

    const draftPool = buildDraftPool(state.draftConfig);
    state.packs = Array.from({ length: state.playerCount * config.numPacks }, () => []);
    state.packTiles = null;
    const shuffled = shuffle([...draftPool], state.rng);
    for (let packIndex = 0; packIndex < state.packs.length; packIndex += 1) {
      state.packs[packIndex] = shuffled.splice(0, config.packSize);
    }
    room.status = 'draft';
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    broadcastDraftStart(room);

    elements.draftSeedFootnote.textContent = (
      `Draft seed: ${state.seed} · keep this with the preset, ruleset, and assignment mode to reproduce the draft.`
    );
    elements.draftSeedFootnote.hidden = false;
    elements.draftExports.hidden = true;
    elements.deckTab.hidden = true;
    elements.openDeckbuilder.hidden = true;
    elements.openDeckbuilder.disabled = true;
    if (elements.restartDraft) elements.restartDraft.hidden = true;
    elements.pickTotal.textContent = `0 / ${picks}`;
    elements.draftProgress.textContent = 'Draft started.';
    elements.packEmpty.hidden = true;
    setShapeControlsDisabled(true);
    switchTab('draft-view');
    renderDraft();
    startPresenceHeartbeat();
    startResyncPolling();
  }

  function broadcastDraftStart(room) {
    postRoomMessage({
      type: 'draft-start',
      roomId: room.id,
      seed: state.seed,
      config: { ...state.draftConfig },
      seats: state.draftSeats.map((seat, index) => ({ ...seat, index })),
      packs: state.packs.map(pack => pack.map(card => card.copyId || card.title)),
      startedAt: Date.now(),
    });
  }

  function mapPackRefs(refs) {
    const byCopy = new Map();
    const byTitle = new Map();
    for (const card of state.pool) {
      if (card.copyId) byCopy.set(card.copyId, card);
      if (card.title) byTitle.set(card.title, card);
    }
    return (Array.isArray(refs) ? refs : []).map(pack => (Array.isArray(pack) ? pack : [])
      .map(ref => byCopy.get(String(ref)) || byTitle.get(String(ref)))
      .filter(Boolean));
  }

  async function handleDraftStart(message) {
    const room = state.activeRoom;
    if (!room || room.id !== message.roomId) return;
    try {
      const config = message.config || {};
      if (config.preset && config.preset !== state.preset) {
        await loadPreset(config.preset);
      }
      if (!state.data) throw new Error('The cube bundle is not loaded.');
      state.packSize = clampDraftInt(config.packSize, state.packSize, 1, 20);
      state.numPacks = clampDraftInt(config.numPacks, state.numPacks, 1, 12);
      state.fillTokens = config.fillTokens !== false;
      state.seed = Number(message.seed) || 0;
      state.rng = mulberry32(state.seed);
      state.draftSeats = (Array.isArray(message.seats) ? message.seats : []).map((seat, index) => ({
        state: ROOM_STATES.includes(seat?.state) ? seat.state : 'off',
        name: normalizeDisplayName(seat?.name),
        clientId: String(seat?.clientId || ''),
        uid: String(seat?.uid || ''),
      }));
      state.draftRoomId = message.roomId;
      state.draftCoordinatorId = message.sender;
      state.draftConfig = { ...config, seed: state.seed };
      state.playerCount = state.draftSeats.length;
      state.players = Array.from({ length: state.playerCount }, () => []);
      state.botLogs = Array.from({ length: state.playerCount }, () => []);
      const uid = state.remote && state.remote.uid;
      state.mySeat = state.draftSeats.findIndex(seat => (uid && seat.uid === uid) || seat.clientId === getClientId());
      state.packs = mapPackRefs(message.packs);
      if (elements.draftExports) elements.draftExports.hidden = true;
      if (elements.deckTab) elements.deckTab.hidden = true;
      if (elements.openDeckbuilder) {
        elements.openDeckbuilder.hidden = true;
        elements.openDeckbuilder.disabled = true;
      }
      state.round = 0;
      state.pick = 0;
      state.seatCursor = 0;
      state.finished = false;
      draftFinishedAnnounced = false;
      state.byHouse = new Map();
      state.eligibleHouses = [];
      state.houseSelections = new Set();
      state.cardSelections = new Map();
      state.slotLabels = new Map();
      state.currentDeck = null;
      state.sideboardCount = 0;
      room.status = 'draft';
      room.updatedAt = Date.now();
      room.version += 1;
      persistRooms();
      broadcastRoom(room);
      elements.draftSeedFootnote.textContent = `Draft seed: ${state.seed} · shared room draft.`;
      elements.draftSeedFootnote.hidden = false;
      elements.draftExports.hidden = true;
      elements.deckTab.hidden = true;
      elements.openDeckbuilder.hidden = true;
      elements.openDeckbuilder.disabled = true;
      elements.pickTotal.textContent = `0 / ${picksPerPlayer()}`;
      elements.packEmpty.hidden = true;
      setShapeControlsDisabled(true);
      switchTab('draft-view');
      renderDraft();
      startPresenceHeartbeat();
      startResyncPolling();
      setLobbyNotice('Draft in progress. AI seats pick automatically; human seats wait for their turn.', '');
    } catch (error) {
      setLobbyNotice(`Could not join the running draft (${error.message}).`, 'error');
    }
  }

  function localPlayerSeat() {
    return state.mySeat >= 0 && state.players[state.mySeat] ? state.mySeat : 0;
  }

  function displaySeatIndex() {
    if (state.mySeat >= 0 && (state.players[state.mySeat] || []).length) return state.mySeat;
    return activeSeatIndex();
  }

  function seatPicksLabel(seatIndex) {
    const seat = state.draftSeats[seatIndex];
    if (!seat) return `Seat ${seatIndex + 1}`;
    if (seat.state === 'ai') return `AI seat ${seatIndex + 1}`;
    return seat.name ? `${seat.name}’s picks` : `Seat ${seatIndex + 1} picks`;
  }

  /* Render the current pack. Tiles are reused across picks keyed by card
   * identity: a pick only removes one card, so rebuilding every tile (and
   * every card <img> — art, house icon, enhancement pips) on each pick was
   * heavy repeated main-thread work that froze the page mid-draft. Now each
   * card's tile is built once and re-used; only the picked card's tile is
   * removed and the remaining tiles' pick-enabled state is refreshed. */
  function renderPack() {
    if (state.finished) {
      elements.packGrid.replaceChildren();
      state.packTiles = null;
      elements.packTitle.textContent = 'Draft complete';
      elements.packCount.textContent = 'Complete';
      elements.draftProgress.textContent = `All ${state.numPacks} rounds complete`;
      elements.packEmpty.hidden = false;
      elements.packEmpty.querySelector('p').textContent = 'Your card pool is ready. Open the deckbuilder to compare houses or download the files you want.';
      renderTurnBanner();
      return;
    }
    const seatIndex = activeSeatIndex();
    const seat = state.draftSeats[seatIndex] || {};
    const pack = getCurrentPack();
    if (!pack || !pack.length) {
      finishDraft();
      return;
    }
    const canPick = canPickForSeat(seatIndex);
    elements.packEmpty.hidden = true;
    elements.packTitle.textContent = `Round ${state.round + 1} · Pick ${state.pick + 1}`;
    elements.packCount.textContent = `${pack.length} cards`;
    elements.draftProgress.textContent = `Round ${state.round + 1} of ${state.numPacks} · Pick ${state.pick + 1} of ${state.packSize} · ${state.playerCount} seats`;

    const grid = elements.packGrid;
    const previous = state.packTiles;
    const tiles = new Map();
    const seatLabel = seat.state === 'ai' ? 'AI seat' : (seat.name || `Player ${seatIndex + 1}`);

    for (let index = 0; index < pack.length; index += 1) {
      const card = pack[index];
      const identity = card.copyId || card.title;
      let tile = previous && previous.get(identity);
      if (tile) {
        // Reuse the existing tile: just refresh its pick-enabled state.
        const button = tile.firstElementChild;
        if (button) {
          button.disabled = !canPick;
          button.classList.toggle('awaiting-pick', !canPick);
        }
      } else {
        tile = document.createElement('article');
        tile.className = 'card-tile';
        const button = document.createElement('button');
        button.type = 'button';
        button.addEventListener('click', () => pickCardByIdentity(identity));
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
      }
      tiles.set(identity, tile);
    }

    // Remove tiles for cards no longer in the pack, then append the rest in
    // pack order. Reusing nodes keeps their already-loaded images in place.
    if (previous) {
      for (const [identity, tile] of previous) {
        if (!tiles.has(identity) && tile.parentNode === grid) grid.removeChild(tile);
      }
    }
    // Reorder: clear and re-append in pack order (cheap for ~packSize nodes).
    grid.replaceChildren();
    for (const tile of tiles.values()) grid.append(tile);
    state.packTiles = tiles;
  }

  function applyPick(seatIndex, card, applied, botLog = null) {
    const seat = state.draftSeats[seatIndex];
    if (!seat || !state.players[seatIndex]) return false;
    if (!Number.isFinite(state.seatCursor)) state.seatCursor = 0;
    const pickNumber = state.round * state.packSize + state.pick + 1;
    state.players[seatIndex].push(card);
    if (seat.state === 'ai') {
      const log = botLog || {
        pick: pickNumber,
        card: serializedCard(card, state.botLogs[seatIndex]?.length || 0),
        score: null,
      };
      state.botLogs[seatIndex].push(log);
    }
    const direction = state.round % 2 === 0 ? 1 : -1;
    const packIndex = state.round * state.playerCount
      + wrapIndex(seatIndex + state.pick * direction, state.playerCount);
    applied.push({
      seat: seatIndex,
      round: state.round,
      packIndex,
      copyId: card.copyId || '',
      title: card.title || '',
      botLog: seat.state === 'ai' ? state.botLogs[seatIndex][state.botLogs[seatIndex].length - 1] : undefined,
    });
    state.seatCursor += 1;
    if (state.seatCursor >= state.playerCount) {
      state.seatCursor = 0;
      state.pick += 1;
      if (state.pick >= state.packSize) {
        state.round += 1;
        state.pick = 0;
      }
      if (state.round >= state.numPacks) finishDraft();
    }
    return true;
  }

  function autoPickFollowingSeats(applied) {
    let guard = 0;
    while (!state.finished && guard < 10000) {
      guard += 1;
      const seatIndex = activeSeatIndex();
      if (seatStateAt(seatIndex) !== 'ai') break;
      const pack = getCurrentPack();
      if (!pack || !pack.length) {
        finishDraft();
        break;
      }
      const choice = chooseBotPick(pack, state.players[seatIndex]);
      const [botCard] = pack.splice(choice.index, 1);
      applyPick(seatIndex, botCard, applied, {
        pick: state.round * state.packSize + state.pick + 1,
        card: serializedCard(botCard, state.botLogs[seatIndex].length),
        score: Number(choice.score.toFixed(3)),
      });
    }
  }

  function broadcastDraftEvent(applied) {
    if (!applied.length && !state.finished) return;
    postRoomMessage({
      type: 'draft-event',
      roomId: state.draftRoomId,
      round: state.round,
      pick: state.pick,
      seatCursor: state.seatCursor,
      activeSeat: state.finished ? null : activeSeatIndex(),
      picks: applied.map(item => ({
        seat: item.seat,
        round: item.round,
        packIndex: item.packIndex,
        copyId: item.copyId,
        title: item.title,
        botLog: item.botLog || null,
      })),
      finished: state.finished,
    });
  }

  function handleDraftEvent(message) {
    if (!state.activeRoom || state.activeRoom.id !== message.roomId) return;
    if (!state.draftSeats.length) return;
    const picks = Array.isArray(message.picks) ? message.picks : [];
    for (const item of picks) {
      const seatIndex = Number(item.seat);
      const round = Number(item.round);
      if (!Number.isInteger(seatIndex) || !Number.isInteger(round)) continue;
      const pack = Number.isInteger(item.packIndex)
        ? state.packs[item.packIndex]
        : state.packs[round * state.playerCount + seatIndex];
      if (!pack || !state.players[seatIndex]) continue;
      const index = pack.findIndex(card => (card.copyId || card.title) === (item.copyId || item.title));
      if (index < 0) continue;
      const [card] = pack.splice(index, 1);
      state.players[seatIndex].push(card);
      if (item.botLog && state.botLogs[seatIndex]) state.botLogs[seatIndex].push(item.botLog);
    }
    if (Number.isFinite(message.round)) state.round = message.round;
    if (Number.isFinite(message.pick)) state.pick = message.pick;
    if (Number.isFinite(message.seatCursor)) state.seatCursor = message.seatCursor;
    if (message.finished) finishDraft(false);
    renderDraft();
    if (state.finished) markRoomFinished();
  }

  function handlePickRequest(message) {
    const room = state.activeRoom;
    if (!room || !isHost(room) || room.id !== message.roomId) return;
    if (!state.draftSeats.length || state.finished) return;
    const seatIndex = Number(message.seat);
    if (seatIndex !== activeSeatIndex() || seatStateAt(seatIndex) !== 'human') return;
    const seat = state.draftSeats[seatIndex];
    const seatClient = seat?.clientId;
    const seatUid = seat?.uid;
    if (seatUid && message.uid !== seatUid) return;
    if (seatClient && message.clientId && message.clientId !== seatClient) return;
    if (!seatUid && seatClient && message.sender && message.sender !== seatClient) return;
    const pack = getCurrentPack();
    const index = Number(message.cardIndex);
    if (!pack || !Number.isInteger(index) || !pack[index]) return;
    const [picked] = pack.splice(index, 1);
    const applied = [];
    applyPick(seatIndex, picked, applied);
    autoPickFollowingSeats(applied);
    renderDraft();
    broadcastDraftEvent(applied);
  }

  function markRoomFinished() {
    const room = state.activeRoom;
    if (!room || room.id !== state.draftRoomId || room.status === 'finished') return;
    room.status = 'finished';
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
  }

  /* Resolve a card tile click to the card's current index in the pack and
   * delegate to pickCard. Tiles are reused across picks (see renderPack), so a
   * tile's position shifts as cards are removed; resolving by card identity at
   * click time keeps the pick correct without rebuilding the grid. */
  function pickCardByIdentity(identity) {
    if (!state.draftSeats.length || state.finished) return;
    const pack = getCurrentPack();
    if (!pack) return;
    const index = pack.findIndex(card => (card.copyId || card.title) === identity);
    if (index < 0) return;
    pickCard(index);
  }

  function pickCard(index) {
    if (!state.draftSeats.length || state.finished) return;
    const seatIndex = activeSeatIndex();
    if (seatStateAt(seatIndex) !== 'human' || !canPickForSeat(seatIndex)) return;
    const room = state.activeRoom;
    if (room && !isHost(room)) {
      if (state.mySeat !== seatIndex) return;
      postRoomMessage({
        type: 'pick-request',
        roomId: room.id,
        seat: seatIndex,
        cardIndex: index,
        uid: state.remote && state.remote.uid,
      });
      return;
    }
    hidePreview();
    const pack = getCurrentPack();
    if (!pack || !pack[index]) return;
    const [picked] = pack.splice(index, 1);
    const applied = [];
    applyPick(seatIndex, picked, applied);
    autoPickFollowingSeats(applied);
    broadcastDraftEvent(applied);
    renderDraft();
    if (state.finished) finishDraft();
  }

  function finishDraft(announce = true) {
    if (draftFinishedAnnounced) return;
    draftFinishedAnnounced = true;
    state.finished = true;
    markRoomFinished();
    if (announce) {
      postRoomMessage({
        type: 'draft-event',
        roomId: state.draftRoomId,
        round: state.round,
        pick: state.pick,
        activeSeat: null,
        picks: [],
        finished: true,
      });
    }
    elements.draftExports.hidden = false;
    elements.deckTab.hidden = false;
    elements.openDeckbuilder.hidden = false;
    elements.packGrid.replaceChildren();
    elements.packEmpty.hidden = false;
    elements.packEmpty.querySelector('p').textContent = 'Your card pool is ready. Open the deckbuilder to compare houses or download the files you want.';
    elements.packTitle.textContent = 'Draft complete';
    elements.packCount.textContent = 'Complete';
    elements.draftProgress.textContent = `All ${state.numPacks} rounds complete`;
    elements.openDeckbuilder.disabled = (state.players[localPlayerSeat()] || []).length === 0;
    if (elements.restartDraft) elements.restartDraft.hidden = false;
    renderTurnBanner();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  }

  /* Restart ends the finished draft locally and returns the player to a fresh
   * lobby, without disturbing anyone already in the deckbuilder. The host's
   * room returns to the lobby state so a new draft can be started in it. */
  function restartDraft() {
    if (!state.draftSeats.length || !state.finished) return;
    const room = state.activeRoom;
    clearDraftState();
    if (room && isHost(room) && room.status === 'finished') {
      room.status = 'lobby';
      room.updatedAt = Date.now();
      room.version += 1;
      persistRooms();
      broadcastRoom(room);
    }
    openLobby();
  }

  function renderTurnBanner() {
    if (!elements.turnBanner) return;
    if (!state.draftSeats.length || state.finished) {
      elements.turnBanner.hidden = true;
      return;
    }
    const seatIndex = activeSeatIndex();
    const seat = state.draftSeats[seatIndex] || {};
    const name = seat.state === 'ai' ? `AI seat ${seatIndex + 1}` : (seat.name || `Player ${seatIndex + 1}`);
    elements.turnBanner.hidden = false;
    elements.turnBannerKicker.textContent = `SEAT ${seatIndex + 1} OF ${state.playerCount}`;
    elements.turnBannerTitle.textContent = seat.state === 'ai' ? `${name} picks automatically` : `${name}, choose a card`;
    elements.turnBannerNote.textContent = canPickForSeat(seatIndex)
      ? 'Pick one card from this pack.'
      : seat.state === 'ai' ? 'Working…' : 'Waiting for this player in another tab.';
    alertNewPick();
  }

  function renderDraftRoster() {
    if (!elements.draftSeatRoster) return;
    elements.draftSeatRoster.replaceChildren();
    if (!state.draftSeats.length) return;
    state.draftSeats.forEach((seat, index) => {
      const chip = document.createElement('span');
      chip.className = `draft-seat-chip seat-${seat.state}${index === activeSeatIndex() ? ' active' : ''}`;
      const number = document.createElement('span');
      number.className = 'draft-seat-number';
      number.textContent = `Seat ${index + 1}`;
      const name = document.createElement('span');
      name.className = 'draft-seat-name';
      name.textContent = seat.state === 'ai' ? 'AI' : (seat.name || 'Open');
      chip.append(number, name);
      if (index === 0 && isHost(state.activeRoom)) {
        const host = document.createElement('span');
        host.className = 'draft-seat-host';
        host.textContent = 'Host';
        chip.append(host);
      }
      elements.draftSeatRoster.append(chip);
    });
  }

  function renderDraft() {
    if (!state.draftSeats.length) return;
    renderPack();
    renderPickSummary();
    renderTurnBanner();
    renderDraftRoster();
    renderDisconnectPanel();
  }

  /* ---------- New-pick alert (flash + soft sound) ----------
   * When a draft event makes it the local player's turn and this browser tab
   * is not focused, the page flashes and (when possible) plays a soft chime.
   * Sound is best-effort: if the audio context cannot start, the flash alone
   * is delivered and no sound is played at all. */
  function playPickChime() {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!state.audioContext) state.audioContext = new Ctx();
      const ctx = state.audioContext;
      if (ctx.state === 'suspended') ctx.resume();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = 660;
      gain.gain.setValueAtTime(0.0001, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.08, ctx.currentTime + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.45);
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.5);
    } catch {
      /* flash alone */
    }
  }

  function alertNewPick() {
    if (!state.draftSeats.length || state.finished) return;
    const seatIndex = activeSeatIndex();
    if (!canPickForSeat(seatIndex)) return;
    const key = `${state.round}:${state.pick}:${seatIndex}`;
    if (state.lastAlertedTurn === key) return;
    state.lastAlertedTurn = key;
    if (document.visibilityState !== 'hidden') return;
    document.body.classList.add('pick-alert');
    window.setTimeout(() => document.body.classList.remove('pick-alert'), 1500);
    playPickChime();
  }

  /* ---------- Disconnect resync ----------
   * While a draft runs, every client posts a presence heartbeat for its seat.
   * The host watches the human seats; when one goes silent (the player
   * closed the tab or lost the room), the host opens a resync vote: the
   * players still present choose to wait or replace the missing seat with a
   * bot. A majority +1 vote wins; if no decision lands within a minute, a
   * fresh vote starts until the draft resumes normally. */
  const PRESENCE_INTERVAL_MS = 10000;
  const PRESENCE_TIMEOUT_MS = 35000;
  const RESYNC_VOTE_MS = 60000;
  const REPLACEMENT_VOTE_COOLDOWN_MS = 60000;

  function startPresenceHeartbeat() {
    stopPresenceHeartbeat();
    if (!state.draftSeats.length || state.finished) return;
    state.presenceTimer = window.setInterval(() => {
      if (!state.draftSeats.length || state.finished) return;
      postRoomMessage({
        type: 'presence',
        roomId: state.draftRoomId,
        seat: state.mySeat,
        clientId: getClientId(),
        ts: Date.now(),
      });
    }, PRESENCE_INTERVAL_MS);
  }

  function stopPresenceHeartbeat() {
    if (state.presenceTimer) {
      window.clearInterval(state.presenceTimer);
      state.presenceTimer = null;
    }
  }

  function startResyncPolling() {
    stopResyncPolling();
    if (!state.draftSeats.length || state.finished) return;
    state.resyncPollTimer = window.setInterval(() => {
      const room = state.activeRoom;
      if (!room || room.id !== state.draftRoomId || !isHost(room) || state.finished) return;
      const now = Date.now();
      if (state.resync) {
        const seatIndex = state.resync.seat;
        if (seatStateAt(seatIndex) !== 'human') {
          clearResync();
          return;
        }
        if (now - (state.presence[seatIndex] || 0) <= PRESENCE_TIMEOUT_MS) {
          // The player came back; let the draft resume normally.
          clearResync();
          return;
        }
        if (now > state.resync.deadline) {
          // No majority within the window: start a fresh vote round.
          state.resync.round += 1;
          state.resync.votes = { wait: new Set(), replace: new Set() };
          state.resync.deadline = now + RESYNC_VOTE_MS;
          broadcastResyncState();
          renderDisconnectPanel();
        }
        return;
      }
      // No active vote: manage the "seat went away, awaiting a vote" state.
      if (state.disconnectSeat != null) {
        const away = state.disconnectSeat;
        if (seatStateAt(away) !== 'human') {
          // Seat is no longer human (e.g. replaced earlier); drop the prompt.
          state.disconnectSeat = null;
          broadcastResyncPending();
          renderDisconnectPanel();
          return;
        }
        if (now - (state.presence[away] || 0) <= PRESENCE_TIMEOUT_MS) {
          // The player came back; drop the prompt and resume normally.
          state.disconnectSeat = null;
          broadcastResyncPending();
          renderDisconnectPanel();
          return;
        }
        // Still away: re-render so the shared-cooldown countdown on the
        // start-replacement-vote button stays accurate.
        renderDisconnectPanel();
        return;
      }
      for (let seatIndex = 0; seatIndex < state.draftSeats.length; seatIndex += 1) {
        const seat = state.draftSeats[seatIndex];
        if (seat.state !== 'human' || seatIndex === state.mySeat) continue;
        if (now - (state.presence[seatIndex] || 0) > PRESENCE_TIMEOUT_MS) {
          // Seat went away: surface a "start replacement vote" prompt instead
          // of auto-opening the vote. The vote starts only when a player
          // clicks the button (subject to the shared cooldown).
          state.disconnectSeat = seatIndex;
          broadcastResyncPending();
          renderDisconnectPanel();
          break;
        }
      }
    }, 5000);
  }

  function stopResyncPolling() {
    if (state.resyncPollTimer) {
      window.clearInterval(state.resyncPollTimer);
      state.resyncPollTimer = null;
    }
  }

  function startResync(seatIndex) {
    state.resync = {
      seat: seatIndex,
      votes: { wait: new Set(), replace: new Set() },
      deadline: Date.now() + RESYNC_VOTE_MS,
      round: 1,
    };
    broadcastResyncState();
    renderDisconnectPanel();
  }

  function clearResync() {
    if (!state.resync && state.disconnectSeat == null) return;
    state.resync = null;
    state.disconnectSeat = null;
    broadcastResyncState();
    broadcastResyncPending();
    renderDisconnectPanel();
  }

  /* Broadcast the "a seat went away, vote not yet started" state so every tab
   * in the room shows the same start-replacement-vote prompt. */
  function broadcastResyncPending() {
    if (state.disconnectSeat == null) {
      postRoomMessage({ type: 'resync-pending-clear', roomId: state.draftRoomId });
      return;
    }
    postRoomMessage({
      type: 'resync-pending',
      roomId: state.draftRoomId,
      seat: state.disconnectSeat,
    });
  }

  /* Start a replacement vote for the away seat. Shared 1-minute cooldown:
   * once any tab starts a vote, every tab in the room must wait the cooldown
   * before another vote can be started. */
  function startReplacementVote() {
    const seatIndex = state.disconnectSeat;
    if (seatIndex == null) return;
    const now = Date.now();
    if (now < state.resyncVoteCooldownUntil) return;
    state.resyncVoteCooldownUntil = now + REPLACEMENT_VOTE_COOLDOWN_MS;
    postRoomMessage({
      type: 'resync-cooldown',
      roomId: state.draftRoomId,
      until: state.resyncVoteCooldownUntil,
    });
    state.disconnectSeat = null;
    startResync(seatIndex);
  }

  function broadcastResyncState() {
    if (!state.resync) {
      postRoomMessage({ type: 'resync-clear', roomId: state.draftRoomId });
      return;
    }
    postRoomMessage({
      type: 'resync-vote',
      roomId: state.draftRoomId,
      seat: state.resync.seat,
      round: state.resync.round,
      deadline: state.resync.deadline,
      decision: null,
    });
  }

  function resyncVoters() {
    return state.draftSeats.filter((seat, index) => seat.state === 'human' && index !== state.resync?.seat).length;
  }

  function resyncMajority() {
    return Math.floor(resyncVoters() / 2) + 1;
  }

  function voteResync(decision) {
    if (!state.resync) return;
    const clientId = getClientId();
    state.resync.votes[decision].add(clientId);
    postRoomMessage({
      type: 'resync-vote',
      roomId: state.draftRoomId,
      seat: state.resync.seat,
      round: state.resync.round,
      deadline: state.resync.deadline,
      decision,
      clientId,
    });
    if (isHost(state.activeRoom)) checkResyncMajority();
    renderDisconnectPanel();
  }

  function checkResyncMajority() {
    const resync = state.resync;
    if (!resync) return;
    const needed = resyncMajority();
    if (resync.votes.replace.size >= needed) {
      resolveResync('replace');
    } else if (resync.votes.wait.size >= needed) {
      resolveResync('wait');
    }
  }

  function resolveResync(decision) {
    const resync = state.resync;
    if (!resync) return;
    state.resync = null;
    postRoomMessage({
      type: 'resync-resolved',
      roomId: state.draftRoomId,
      seat: resync.seat,
      decision,
    });
    if (decision === 'replace') {
      if (isHost(state.activeRoom)) applyResyncReplace(resync.seat);
      // The seat is now a bot; no longer "away", so drop the prompt.
      state.disconnectSeat = null;
      broadcastResyncPending();
    } else {
      // Wait: the draft stays paused. Keep the seat marked as away so the
      // "start replacement vote" button reappears (after the shared cooldown)
      // if the player still hasn't returned. The poll clears it if they do.
      state.disconnectSeat = resync.seat;
      broadcastResyncPending();
    }
    renderDisconnectPanel();
  }

  function applyResyncReplace(seatIndex) {
    const room = state.activeRoom;
    const draftSeat = state.draftSeats[seatIndex];
    if (!room || !draftSeat) return;
    draftSeat.state = 'ai';
    draftSeat.name = '';
    draftSeat.clientId = '';
    draftSeat.uid = '';
    const roomSeat = room.seats[seatIndex];
    if (roomSeat) {
      roomSeat.state = 'ai';
      roomSeat.name = '';
      roomSeat.clientId = '';
      roomSeat.uid = '';
      if (roomSeat.uid && room.members) delete room.members[roomSeat.uid];
    }
    room.updatedAt = Date.now();
    room.version += 1;
    persistRooms();
    broadcastRoom(room);
    const applied = [];
    autoPickFollowingSeats(applied);
    renderDraft();
    if (applied.length) broadcastDraftEvent(applied);
  }

  function renderDisconnectPanel() {
    const panel = elements.disconnectPanel;
    if (!panel) return;
    if ((!state.resync && state.disconnectSeat == null) || !state.draftSeats.length || state.finished) {
      panel.hidden = true;
      panel.replaceChildren();
      return;
    }
    panel.hidden = false;
    panel.replaceChildren();

    // Active vote in progress: show the wait/replace vote buttons.
    if (state.resync) {
      const seatIndex = state.resync.seat;
      const seat = state.draftSeats[seatIndex];
      const label = seat?.name || `Player ${seatIndex + 1}`;
      const voters = resyncVoters();
      const needed = resyncMajority();
      const text = document.createElement('p');
      text.className = 'disconnect-text';
      text.textContent = `Seat ${seatIndex + 1} (${label}) went away. Vote to wait or replace them with a bot — ${needed} of ${voters} votes needed.`;
      panel.append(text);
      const row = document.createElement('div');
      row.className = 'disconnect-actions';
      for (const [decision, label2] of [['wait', 'Wait for the player'], ['replace', 'Replace with a bot']]) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `button ${decision === 'replace' ? 'button-secondary' : 'button-primary'}`;
        button.textContent = label2;
        button.addEventListener('click', () => voteResync(decision));
        row.append(button);
      }
      panel.append(row);
      return;
    }

    // Seat went away, no vote started yet: show the start-replacement-vote
    // button. Disabled (with a countdown) while the shared cooldown is active.
    const seatIndex = state.disconnectSeat;
    const seat = state.draftSeats[seatIndex];
    const label = seat?.name || `Player ${seatIndex + 1}`;
    const now = Date.now();
    const onCooldown = now < state.resyncVoteCooldownUntil;
    const remaining = onCooldown ? Math.ceil((state.resyncVoteCooldownUntil - now) / 1000) : 0;
    const text = document.createElement('p');
    text.className = 'disconnect-text';
    text.textContent = `Seat ${seatIndex + 1} (${label}) went away. Start a replacement vote to wait or replace them with a bot.`;
    panel.append(text);
    const row = document.createElement('div');
    row.className = 'disconnect-actions';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'button button-primary';
    if (onCooldown) {
      button.disabled = true;
      button.textContent = `Start replacement vote · ${remaining}s`;
    } else {
      button.textContent = 'Start replacement vote';
      button.addEventListener('click', startReplacementVote);
    }
    row.append(button);
    panel.append(row);
  }

  function renderPickSummary() {
    const seatIndex = displaySeatIndex();
    const picks = state.players[seatIndex] || [];
    elements.pickTotal.textContent = `${picks.length} / ${picksPerPlayer()}`;
    elements.picks.replaceChildren();
    elements.openDeckbuilder.disabled = picks.length === 0;
    if (!picks.length) {
      elements.picks.className = 'pick-summary empty-copy';
      elements.picks.textContent = seatIndex === state.mySeat
        ? 'Your drafted cards will appear here, grouped by house.'
        : 'This seat has not picked yet.';
      return;
    }
    elements.picks.className = 'pick-summary';
    elements.picksHeading.textContent = seatIndex === state.mySeat ? 'Your picks' : seatPicksLabel(seatIndex);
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

  function exportSeatLabel(index) {
    const seat = state.draftSeats[index];
    if (seat?.state === 'human' && seat.name) return seat.name;
    if (seat?.state === 'ai') return `AI seat ${index + 1}`;
    return `Player ${index + 1}`;
  }

  function exportDraft() {
    const result = {};
    state.players.forEach((picks, index) => {
      result[exportSeatLabel(index)] = picks.map((card, cardIndex) => serializedCard(card, cardIndex));
    });
    result._meta = {
      preset: state.preset,
      seed: state.seed,
      players: state.playerCount,
      rounds: state.numPacks,
      packSize: state.packSize,
      ruleset: state.ruleset,
      fillPodWithTokens: state.fillTokens,
      seats: state.draftSeats.map((seat, index) => ({ seat: index + 1, state: seat.state, name: seat.name })),
    };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-draft-${stamp}.json`);
  }

  function exportBotPicks() {
    const players = [];
    state.draftSeats.forEach((seat, index) => {
      if (seat.state !== 'ai') return;
      players.push({
        player: `AI seat ${index + 1}`,
        picks: state.botLogs[index] || [],
      });
    });
    const result = {
      preset: state.preset,
      seed: state.seed,
      _meta: { preset: state.preset, seed: state.seed, players: state.playerCount, rounds: state.numPacks, packSize: state.packSize, ruleset: state.ruleset, fillPodWithTokens: state.fillTokens },
      players,
    };
    const stamp = state.seed == null ? 'draft' : `seed-${state.seed}`;
    downloadJson(result, `cubeforge-${state.preset}-bot-picks-${stamp}.json`);
  }

  function buildHouseMap() {
    const draftedByHouse = new Map();
    const companionTitlesByHouse = new Map();
    for (const card of state.players[localPlayerSeat()] || []) {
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
    const picks = state.players[localPlayerSeat()] || [];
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
      state.sideboardCount = (state.players[localPlayerSeat()] || []).length - Object.values(chosen).reduce((sum, cards) => sum + cards.length, 0);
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

  function viewFromHash() {
    const match = /(?:^|[#&])view=([a-z-]+)/.exec(window.location.hash || '');
    return match ? match[1] : '';
  }

  function switchTab(viewId, { fromHash = false } = {}) {
    // While a draft is running, opening another view (Info, Cubes, deckbuilder)
    // must not navigate away from the draft: the view opens in a new browser
    // tab instead, leaving the draft tab active.
    if (state.draftSeats.length && !state.finished && viewId !== 'draft-view' && !fromHash) {
      const target = `${window.location.pathname}${window.location.search}#view=${viewId}`;
      window.open(target, '_blank');
      return;
    }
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
    if (viewId === 'lobby-view') renderLobby();
    if (viewId === 'draft-view' && state.draftSeats.length) renderDraft();
    window.history.replaceState(null, '', `#view=${viewId}`);
  }

  document.querySelectorAll('.tab').forEach((tab) => {
    if (tab.dataset.tab === 'draft-view') {
      tab.addEventListener('click', startDraft);
      return;
    }
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });
  window.addEventListener('hashchange', () => {
    const view = viewFromHash();
    if (view) switchTab(view, { fromHash: true });
  });
  window.addEventListener('storage', (event) => {
    if (event.key !== STORAGE_KEYS.rooms) return;
    state.rooms = loadRooms();
    if (state.activeRoom) {
      const room = findRoom(state.activeRoom.id);
      if (room) {
        state.activeRoom = room;
        state.mySeat = room.seats.findIndex(seat => seat.clientId === getClientId());
      } else {
        state.activeRoom = null;
        state.mySeat = -1;
      }
    }
    renderLobby();
  });
  elements.contentsSearch.addEventListener('input', renderCubeContents);
  elements.openDeckbuilder.addEventListener('click', () => switchTab('deck-view'));
  if (elements.restartDraft) elements.restartDraft.addEventListener('click', restartDraft);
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
    updateRoomCreationAvailability();
    updateRoomCreationSummary();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  });
  for (const input of [elements.packSize, elements.numPacks]) {
    input.addEventListener('input', () => {
      syncShapeFromInputs();
      updateRulesetDisplays();
      updateRoomCreationAvailability();
      updateRoomCreationSummary();
      if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
    });
  }
  elements.fillTokensToggle.addEventListener('change', () => {
    syncShapeFromInputs();
    updateRulesetDisplays();
    updateRoomCreationAvailability();
    updateRoomCreationSummary();
    if ($('#deck-view').classList.contains('active')) renderDeckbuilder();
  });
  elements.preset.addEventListener('change', async () => {
    if (state.players[localPlayerSeat()]?.length && !window.confirm('Change preset and discard the in-memory draft?')) {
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
    updateRoomCreationAvailability();
    updateRoomCreationSummary();
  });

  elements.seed.addEventListener('input', updateRoomCreationSummary);
  elements.createRoom.addEventListener('click', createRoom);
  elements.roomNameInput.addEventListener('input', updateRoomCreationSummary);
  elements.changeNameButton.addEventListener('click', changeDisplayName);
  elements.copyRoomCode.addEventListener('click', copyRoomCode);
  elements.leaveRoom.addEventListener('click', leaveRoom);
  elements.seatCountMinus.addEventListener('click', () => changeSeatCount(-1));
  elements.seatCountPlus.addEventListener('click', () => changeSeatCount(1));
  elements.fillSeatsAi.addEventListener('click', fillSeatsWithAi);
  elements.collapseNewRoom.addEventListener('click', () => toggleCollapse(elements.roomCreationPanel, elements.collapseNewRoom));
  elements.collapseOpenRooms.addEventListener('click', () => toggleCollapse(elements.roomBrowserPanel, elements.collapseOpenRooms));
  elements.startRoomDraft.addEventListener('click', startRoomDraft);
  elements.nameSave.addEventListener('click', () => submitDisplayName(elements.displayNameInput.value));
  elements.nameCancel.addEventListener('click', () => resolveNamePrompt(''));
  elements.nameForm.addEventListener('submit', (event) => {
    event.preventDefault();
    submitDisplayName(elements.displayNameInput.value);
  });
  elements.passwordSubmit.addEventListener('click', () => submitPassword(elements.passwordEntry.value));
  elements.passwordCancel.addEventListener('click', () => {
    state.pendingJoinRoomId = '';
    closePasswordDialog();
  });
  elements.passwordForm.addEventListener('submit', (event) => {
    event.preventDefault();
    submitPassword(elements.passwordEntry.value);
  });
  elements.nameDialog.addEventListener('click', (event) => {
    if (event.target === elements.nameDialog) resolveNamePrompt('');
  });
  elements.nameDialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    resolveNamePrompt('');
  });
  elements.passwordDialog.addEventListener('click', (event) => {
    if (event.target === elements.passwordDialog) {
      state.pendingJoinRoomId = '';
      closePasswordDialog();
    }
  });
  elements.passwordDialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    state.pendingJoinRoomId = '';
    closePasswordDialog();
  });

  initializeLab();
})();
