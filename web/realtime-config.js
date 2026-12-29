/* Optional Firebase relay configuration.
 *
 * Leave enabled false for the local-first build: rooms sync between tabs with
 * BroadcastChannel and room metadata stays in localStorage. To connect two
 * devices, create a free Firebase project, enable Anonymous sign-in and a
 * Realtime Database, then paste the web config below and set enabled to true.
 * The web config values are publishable identifiers, not secrets; the database
 * security rules are what protect the room data. If the relay fails to
 * connect, the Lab shows the exact reason in the Lobby; see the
 * Troubleshooting section of docs/multiplayer-cloud.md for the console steps.
 *
 * This build is wired to the cubeforge-lab Firebase project. Set enabled to
 * false to return to the local-only (same-browser) room mode.
 */
window.CUBEFORGE_REALTIME = {
  enabled: true,
  provider: 'firebase',
  firebase: {
    apiKey: "AIzaSyD5opyhiyXeob95Njmd8VboYWGIOn_8P8o",
    authDomain: "cubeforge-lab.firebaseapp.com",
    databaseURL: "https://cubeforge-lab-default-rtdb.europe-west1.firebasedatabase.app",
    projectId: "cubeforge-lab",
    storageBucket: "cubeforge-lab.firebasestorage.app",
    messagingSenderId: "765302823788",
    appId: "1:765302823788:web:1f6a840d2f9545ddde7149",
  },
};
