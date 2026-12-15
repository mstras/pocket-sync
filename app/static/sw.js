// Pocket Library service worker. It only exists so Android can install the app, which puts
// "Pocket Library" in the share sheet. Shared audio is posted straight to /share-target.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
