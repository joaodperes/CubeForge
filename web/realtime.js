/* Optional Firebase relay for cross-device rooms.
 *
 * This file is deliberately loaded before app.js. When CUBEFORGE_REALTIME is
 * disabled (the default) it installs nothing and the Lab keeps working exactly
 * as before with localStorage + BroadcastChannel. When enabled it signs the
 * browser in anonymously and mirrors room documents and draft messages through
 * a Firebase Realtime Database so a second device can join the same table.
 *
 * The relay is transport only: room documents go to rooms/{roomCode}, join
 * requests to rooms/{roomCode}/joinRequests/{uid}, and every draft message
 * (draft-start, draft-event, pick-request, leave, join-approved,
 * join-declined) to rooms/{roomCode}/messages. The host tab remains the
 * authority for seats, pack order, and bot picks; nothing here runs draft
 * logic. Keep the Realtime Database rules from docs/multiplayer-cloud.md in
 * sync with these paths.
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
  };

  // The public relay API handed back to app.js. init() returns this object
  // (not the internal runtime) so callers can use listen/subscribeRoom/
  // unlistenJoinRequests etc. without "is not a function" errors.
  let api;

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

  function relayError(message, cause) {
    const error = new Error(message);
    if (cause) error.cause = cause;
    return error;
  }

  /* A successful read or write proves the permission/config problem that set
   * runtime.error is resolved, so clear it. Without this, a PERMISSION_DENIED
   * from before the security rules were fixed would stay set forever and keep
   * surfacing in the lobby even after the relay works. */
  function clearError() {
    runtime.error = null;
  }

  async function init() {
    if (!CONFIG.enabled) {
      runtime.localOnly = true;
      return api;
    }
    const firebaseConfig = CONFIG.firebase || {};
    const missing = ['apiKey', 'authDomain', 'databaseURL', 'projectId']
      .filter((field) => !String(firebaseConfig[field] || '').trim());
    if (missing.length) {
      runtime.localOnly = true;
      runtime.error = relayError(`Firebase config is incomplete: ${missing.join(', ')} are required in web/realtime-config.js.`);
      return api;
    }
    try {
      // Compat bundles implement the namespaced API this file uses
      // (firebase.database(), firebase.auth(), db.ref(...).on(...)). The
      // modular bundles only expose the function-based API, so loading
      // firebase-database.js instead would leave firebase.database undefined.
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-app-compat.js`);
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-database-compat.js`);
      await loadScript(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-auth-compat.js`);
      const firebase = window.firebase;
      if (!firebase || typeof firebase.database !== 'function' || typeof firebase.auth !== 'function') {
        throw new Error('The Firebase compat SDK did not initialize; check the SDK bundle URLs in web/realtime.js.');
      }
      runtime.app = firebase.initializeApp(firebaseConfig);
      runtime.db = firebase.database();
      runtime.auth = firebase.auth();
      if (!runtime.auth.currentUser) {
        try {
          await runtime.auth.signInAnonymously();
        } catch (cause) {
          throw relayError('Firebase anonymous sign-in failed; enable Anonymous sign-in in the Firebase console (Authentication → Sign-in method).', cause);
        }
      }
      runtime.uid = runtime.auth.currentUser ? runtime.auth.currentUser.uid : '';
      runtime.ready = Boolean(runtime.uid);
      runtime.localOnly = !runtime.ready;
      if (!runtime.ready) runtime.error = relayError('Firebase sign-in did not return a user.');
      return api;
    } catch (error) {
      runtime.localOnly = true;
      runtime.ready = false;
      runtime.error = error;
      return api;
    }
  }

  function roomRef(roomId) {
    return runtime.db.ref('rooms').child(String(roomId));
  }

  /* Every Firebase listener below passes an error callback so a rules or
   * permission problem surfaces as a readable relay error instead of silence. */
  function describeDatabaseError(error) {
    if (error && error.code === 'PERMISSION_DENIED') {
      return relayError('Realtime Database denied access; check the security rules in docs/multiplayer-cloud.md.', error);
    }
    return relayError(`Cloud relay error: ${(error && error.message) || 'unknown Firebase error'}.`, error);
  }

  function send(roomId, message) {
    if (!runtime.ready || !roomId) return false;
    try {
      swallowWrite(roomRef(roomId).child('messages').push({
        ...message,
        sender: runtime.uid,
        at: Date.now(),
      }));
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
      clearError();
      const value = snapshot.val();
      if (value && typeof handler === 'function') handler(value);
    }, (error) => {
      runtime.error = describeDatabaseError(error);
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

  function detachAll() {
    for (const roomId of Array.from(runtime.messageListeners.keys())) unlisten(roomId);
    for (const roomId of Array.from(runtime.roomListeners.keys())) unsubscribeRoom(roomId);
    for (const roomId of Array.from(runtime.joinListeners.keys())) unlistenJoinRequests(roomId);
  }

  function subscribeRoom(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unsubscribeRoom(roomId);
    const handle = roomRef(roomId).on('value', (snapshot) => {
      clearError();
      if (typeof handler === 'function') handler(roomId, snapshot.exists() ? snapshot.val() : null);
    }, (error) => {
      runtime.error = describeDatabaseError(error);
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

  /* Attach a rejection handler to a Firebase write promise so a rules/permission
   * failure surfaces as runtime.error instead of an uncaught "in promise" error
   * spamming the console. A fulfilled write clears any stale error, since a
   * successful write proves the rules now allow it. */
  function swallowWrite(promise) {
    if (promise && typeof promise.then === 'function') {
      promise.then(clearError, (error) => { runtime.error = describeDatabaseError(error); });
    }
    return promise;
  }

  function writeRoom(room) {
    if (!runtime.ready || !room) return false;
    try {
      const document = { ...room };
      delete document.password;
      swallowWrite(roomRef(room.code || room.id).set(document));
      return true;
    } catch {
      return false;
    }
  }

  function deleteRoom(roomId) {
    if (!runtime.ready || !roomId) return false;
    try {
      swallowWrite(roomRef(roomId).remove());
      return true;
    } catch {
      return false;
    }
  }

  function requestJoin(roomId, passwordHash, name, clientId) {
    if (!runtime.ready || !roomId) return Promise.reject(relayError('Relay not ready.'));
    return swallowWrite(roomRef(roomId).child('joinRequests').child(runtime.uid).set({
      name: String(name || ''),
      passwordHash: String(passwordHash || ''),
      clientId: String(clientId || ''),
      at: Date.now(),
    })).catch(() => {
      throw relayError('The join request was not delivered to the cloud relay.');
    });
  }

  function listenJoinRequests(roomId, handler) {
    if (!runtime.ready || !roomId) return false;
    unlistenJoinRequests(roomId);
    const ref = roomRef(roomId).child('joinRequests');
    const handle = ref.on('value', (snapshot) => {
      clearError();
      const value = snapshot.val() || {};
      const list = Object.keys(value).map((key) => ({ uid: key, ...value[key] }));
      if (typeof handler === 'function') handler(roomId, list);
    }, (error) => {
      runtime.error = describeDatabaseError(error);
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
      swallowWrite(roomRef(roomId).child('joinRequests').child(String(uid)).remove());
      return true;
    } catch {
      return false;
    }
  }

  api = {
    init,
    send,
    listen,
    unlisten,
    detachAll,
    subscribeRoom,
    unsubscribeRoom,
    writeRoom,
    deleteRoom,
    requestJoin,
    listenJoinRequests,
    unlistenJoinRequests,
    removeJoinRequest,
    isRemote: () => !runtime.localOnly,
    get localOnly() { return runtime.localOnly; },
    get ready() { return runtime.ready; },
    get uid() { return runtime.uid; },
    get error() { return runtime.error; },
  };
  window.CubeForgeRealtime = api;
})();
