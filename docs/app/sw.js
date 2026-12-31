// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 The Pi Floodlight Scoreboard authors
// The trial of phone alerts: shows what a board sends, with the panel's picture, and keeps how long it took.
'use strict';
const PICS = 'pics-1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

function db() {
  return new Promise((ok, no) => {
    const r = indexedDB.open('alerts', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('got', { keyPath: 'at' });
    r.onsuccess = () => ok(r.result);
    r.onerror = () => no(r.error);
  });
}
async function keep(row) {
  const d = await db();
  await new Promise((ok, no) => { const t = d.transaction('got', 'readwrite'); t.objectStore('got').put(row); t.oncomplete = ok; t.onerror = () => no(t.error); });
  d.close();
}

// The panel's 128 x 32 dots come inside the alert; the wall, the frame and the glow are drawn here.
async function picture(b64) {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const im = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
  const small = new OffscreenCanvas(im.width, im.height), s = small.getContext('2d');
  s.drawImage(im, 0, 0);
  const px = s.getImageData(0, 0, im.width, im.height).data;
  const W = 720, H = 360, K = 640 / im.width, w = 640, h = im.height * K, x0 = 40, y0 = (H - h) / 2 - 6;
  const c = new OffscreenCanvas(W, H), g = c.getContext('2d');
  g.fillStyle = '#14151B'; g.fillRect(0, 0, W, H);
  g.filter = 'blur(38px)'; g.globalAlpha = 0.75; g.drawImage(small, x0, y0, w, h); g.filter = 'none'; g.globalAlpha = 1;
  g.fillStyle = '#2C2D34'; g.fillRect(x0 - 12, y0 - 12, w + 24, h + 24);
  g.fillStyle = '#0B0B0D'; g.fillRect(x0 - 10, y0 - 10, w + 20, h + 20);
  for (let y = 0; y < im.height; y++) for (let x = 0; x < im.width; x++) {
    const i = (y * im.width + x) * 4, on = px[i] + px[i + 1] + px[i + 2] > 0;
    g.fillStyle = on ? 'rgb(' + px[i] + ',' + px[i + 1] + ',' + px[i + 2] + ')' : '#17171A';
    g.beginPath(); g.arc(x0 + (x + 0.5) * K, y0 + (y + 0.5) * K, K * 0.43, 0, 6.2832); g.fill();
  }
  return c.convertToBlob({ type: 'image/png' });
}
async function asData(blob) {
  const b = new Uint8Array(await blob.arrayBuffer());
  let s = '';
  for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode.apply(null, b.subarray(i, i + 8192));
  return 'data:' + blob.type + ';base64,' + btoa(s);
}
const took = ms => ms < 9950 ? (Math.max(0, ms) / 1000).toFixed(1) + ' seconds' : ms < 90000 ? Math.round(ms / 1000) + ' seconds' : Math.round(ms / 60000) + ' minutes';

async function show(m) {
  const now = Date.now(), ms = now - (m.o || 0) - m.t, o = { body: m.b + '\nTook ' + took(ms), icon: 'icon-192.png', badge: 'badge-96.png', tag: 'a' + m.n, timestamp: m.t + (m.o || 0) };
  let pic = m.p ? m.how : 'none', err = '';
  if (m.p) try {
    const blob = await picture(m.p);
    if (m.how === 'cache') {
      const at = new URL('pic/' + m.n + '-' + now + '.png', self.registration.scope).href;
      await (await caches.open(PICS)).put(at, new Response(blob, { headers: { 'Content-Type': blob.type } }));
      o.image = at;
    } else o.image = await asData(blob);
  } catch (e) { err = String(e && e.message || e); }
  await self.registration.showNotification(m.h, o);
  await keep({ at: now, n: m.n, h: m.h, ms, pic, err });
  for (const c of await self.clients.matchAll({ includeUncontrolled: true })) c.postMessage('got');
}
self.addEventListener('push', e => {
  let m = null;
  try { m = e.data.json(); } catch (x) { /* shown below: a phone takes the permission away after an alert that shows nothing */ }
  e.waitUntil(m && m.t ? show(m) : self.registration.showNotification('Floodlight', { body: 'An alert came that this page could not read.', icon: 'icon-192.png', badge: 'badge-96.png' }));
});
self.addEventListener('fetch', e => {
  if (e.request.url.startsWith(self.registration.scope + 'pic/')) e.respondWith(caches.open(PICS).then(c => c.match(e.request.url)).then(r => r || new Response('', { status: 404 })));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil((async () => {
    for (const c of await self.clients.matchAll({ type: 'window', includeUncontrolled: true })) if (c.url.startsWith(self.registration.scope)) return c.focus();
    return self.clients.openWindow(self.registration.scope);
  })());
});
