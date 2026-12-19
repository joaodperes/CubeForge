/* Optional Firebase relay for cross-device rooms.
 *
 * This file is deliberately loaded before app.js. When CUBEFORGE_REALTIME is
 * disabled (the default) it installs nothing and the Lab keeps working exactly
 * as before with localStorage + BroadcastChannel. When enabled it signs the
 * browser in anonymously and mirrors room documents and draft messages through
 * a Firebase Realtime Database so a second device can join the same table.
 */
(function () {
  'use strict';

  const CONFIG = window.CUBEFORGE_REALTIME || {};
  const FIREBASE_VERSION = '9.23.0';
  const runtime = {
    config: CONFIG,
    localOnly: !CONFIG.enabled,
    ready: false,
    error: null,
    uid: '',
    app: null,
    db: null,
    auth: null,
    messageListeners: new Map(),
    roomListeners: new Map(),
    joinListeners: new Map(),
    requestListeners: new Map(),
    onMessage: null,
    onRoom: null,
    onJoinRequest: null,
  };

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = src;
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error(`Could not load ${src}`));
      document.head.appendChild(script);
    });
  }

  async function init() {
    if (!CONFIG.enabled) {
      runtime.localOnly = true;
      return runtime;
    }
    const firebaseConfig = CONFIG.firebase || {};
    if (!firebaseConfig.databaseURL) {
      runtime.localOnly = true;
      runtime.error = new Error('Firebase databaseURL is missing.');
      return runtime;
    }
    try {
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-app.js`);
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-database.js`);
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-auth.js`);
      const firebase = window.firebase;
      if (!firebase || !firebase.database) {
        throw new Error('The Firebase SDK did not initialize.');
      }
      runtime.app = firebase.initializeApp(firebaseConfig);
      runtime.db = firebase.database();
      runtime.auth = firebase.auth();
      if (!runtime.auth.currentUser) {
        await runtime.auth.signInAnonymously();
      }
      runtime.uid = runtime.auth.currentUser ? runtime.auth.currentUser.uid : '';
      runtime.ready = Boolean(runtime.uid);
      runtime.localOnly = !runtime.ready;
      if (!runtime.ready) runtime.error = new Error('Firebase sign-in did not return a user.');
      return runtime;
    } catch (error) {
      runtime.localOnly = true;
      runtime.ready = false;
      runtime.error = error;
      return runtime;
    }
  }

  function roomRef(roomId) {
    return runtime.db.ref('rooms').child(String(roomId));
  }

  function send(roomId, message) {
    if (!runtime.ready || !roomId) return false;
    try {
      roomRef(roomId).child('messages').push({
        ...message,
        sender: runtime.uid,
        at: Date.now(),
      });
      return true;
    } catch {
      return false;
    }
  }

  function listen(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unlisten(roomId);
    const ref = roomRef(roomId).child('messages');
    const handle = ref.on('child_added', (snapshot) => {
      const value = snapshot.val();
      if (value && typeof handler === 'function') handler(value);
    });
    runtime.messageListeners.set(roomId, handle);
    return true;
  }

  function unlisten(roomId) {
    const handle = runtime.messageListeners.get(roomId);
    if (handle && runtime.db) {
      try { runtime.db.ref('rooms').child(String(roomId)).child('messages').off('child_added', handle); } catch { /* ignore */ }
    }
    runtime.messageListeners.delete(roomId);
  }

  function subscribeRoom(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unsubscribeRoom(roomId);
    const handle = roomRef(roomId).on('value', (snapshot) => {
      if (typeof handler === 'function') handler(roomId, snapshot.exists() ? snapshot.val() : null);
    });
    runtime.roomListeners.set(roomId, handle);
    return true;
  }

  function unsubscribeRoom(roomId) {
    const handle = runtime.roomListeners.get(roomId);
    if (handle && runtime.db) {
      try { runtime.db.ref('rooms').child(String(roomId)).off('value', handle); } catch { /* ignore */ }
    }
    runtime.roomListeners.delete(roomId);
  }

  function writeRoom(room) {
    if (!runtime.ready || !room) return false;
    try {
      const document = { ...room };
      delete document.password;
      roomRef(room.code || room.id).set(document);
      return true;
    } catch {
      return false;
    }
  }

  function deleteRoom(roomId) {
    if (!runtime.ready || !roomId) return false;
    try {
      roomRef(roomId).remove();
      return true;
    } catch {
      return false;
    }
  }

  function requestJoin(roomId, passwordHash, name, clientId) {
    if (!runtime.ready || !roomId) return Promise.reject(new Error('Relay not ready.'));
    return roomRef(roomId).child('joinRequests').child(runtime.uid).set({
      name: String(name || ''),
      passwordHash: String(passwordHash || ''),
      clientId: String(clientId || ''),
      at: Date.now(),
    });
  }

  function listenJoinRequests(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unlistenJoinRequests(roomId);
    const ref = roomRef(roomId).child('joinRequests');
    const handle = ref.on('value', (snapshot) => {
      const value = snapshot.val() || {};
      const list = Object.keys(value).map((key) => ({ uid: key, ...value[key] }));
      if (typeof handler === 'function') handler(roomId, list);
    });
    runtime.joinListeners.set(roomId, handle);
    return true;
  }

  function unlistenJoinRequests(roomId) {
    const handle = runtime.joinListeners.get(roomId);
    if (handle && runtime.db) {
      try { runtime.db.ref('rooms').child(String(roomId)).child('joinRequests').off('value', handle); } catch { /* ignore */ }
    }
    runtime.joinListeners.delete(roomId);
  }

  function removeJoinRequest(roomId, uid) {
    if (!runtime.ready || !roomId || !uid) return false;
    try {
      roomRef(roomId).child('joinRequests').child(String(uid)).remove();
      return true;
    } catch {
      return false;
    }
  }

  function writePickRequest(roomId, seatIndex, cardIndex, clientId) {
    if (!runtime.ready || !roomId) return false;
    try {
      roomRef(roomId).child('requests').child(String(seatIndex)).set({
        cardIndex: Number(cardIndex),
        clientId: String(clientId || ''),
        at: Date.now(),
      });
      return true;
    } catch {
      return false;
    }
  }

  function listenPickRequests(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unlistenPickRequests(roomId);
    const ref = roomRef(roomId).child('requests');
    const handle = ref.on('value', (snapshot) => {
      const value = snapshot.val() || {};
      const list = Object.keys(value).map((key) => ({ seat: Number(key), ...value[key] }));
      if (typeof handler === 'function') handler(list);
    });
    runtime.requestListeners.set(roomId, handle);
    return true;
  }

  function unlistenPickRequests(roomId) {
    const handle = runtime.requestListeners.get(roomId);
    if (handle && runtime.db) {
      try { runtime.db.ref('rooms').child(String(roomId)).child('requests').off('value', handle); } catch { /* ignore */ }
    }
    runtime.requestListeners.delete(roomId);
  }

  async function hashPassword(value) {
    if (!window.crypto || !window.crypto.subtle || typeof TextEncoder === 'undefined') throw new Error('Password hashing is unavailable.');
    const bytes = new TextEncoder().encode(String(value || ''));
    const digest = await window.crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest)).map((byte) => byte.toString(16).padStart(2, '0')).join('');
  }

  window.CubeForgeRealtime = {
    init,
    send,
    listen,
    unlisten,
    subscribeRoom,
    unsubscribeRoom,
    writeRoom,
    deleteRoom,
    requestJoin,
    listenJoinRequests,
    unlistenJoinRequests,
    removeJoinRequest,
    writePickRequest,
    listenPickRequests,
    unlistenPickRequests,
    hashPassword,
    isRemote: () => !runtime.localOnly,
    get uid() { return runtime.uid; },
    get error() { return runtime.error; },
  };
})();
