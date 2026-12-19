/* Optional Firebase relay configuration.
 *
 * Leave enabled false for the local-first build: rooms sync between tabs with
 * BroadcastChannel and room metadata stays in localStorage. To connect two
 * devices, create a free Firebase project, enable Anonymous sign-in and a
 * Realtime Database, then paste the web config below and set enabled to true.
 * The web config values are publishable identifiers, not secrets; the database
 * security rules are what protect the room data.
 */
window.CUBEFORGE_REALTIME = {
  enabled: false,
  provider: 'firebase',
  firebase: {
    apiKey: '',
    authDomain: '',
    databaseURL: '',
    projectId: '',
  },
};
