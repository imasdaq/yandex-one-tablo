// A tab can expose chrome://ntp/ only while it is being created.
// Remember positive identifications in memory, never browsing history.
const ntp = /^(?:chrome|browser|yandex):\/\/ntp\/?$/;
const confirmed = new Map();
const manual = new Map();
let sequence = 0;
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

function ordinary(t) {
  return t && !t.pinned && !t.incognito && !t.audible &&
    (t.groupId ?? -1) === -1 && (t.splitViewId ?? -1) === -1;
}

function sameSpace(a, b) {
  return a.windowId === b.windowId && a.spaceId === b.spaceId;
}

function explicit(t) {
  return ntp.test(t.pendingUrl || t.url) && (!t.url || ntp.test(t.url));
}

function tableau(t, forRemoval = false) {
  if (!ordinary(t)) return false;
  if (t.pendingUrl || t.url) return explicit(t);
  // Yandex 26 hides the loaded Tableau's URL and title. Missing fields alone
  // may be used to choose a focus target, never to authorize a close.
  if (t.spaceId == null || t.url !== undefined || t.title !== undefined) return false;
  return confirmed.has(t.id) || (!forRemoval && t.status === 'complete');
}

const safeGet = id => chrome.tabs.get(id).catch(() => null);
const recent = (a,b) => Number(b.active) - Number(a.active) ||
  (b.lastAccessed || 0) - (a.lastAccessed || 0) || a.index - b.index;

chrome.tabs.onRemoved.addListener(id => confirmed.delete(id));
chrome.tabs.onDetached.addListener(id => confirmed.delete(id));
chrome.tabs.onUpdated.addListener((id, change, tab) => {
  if ((change.url && !ntp.test(change.url)) ||
      (tab.pendingUrl && !ntp.test(tab.pendingUrl))) confirmed.delete(id);
});

chrome.tabs.onCreated.addListener(tab => {
  if (!ordinary(tab) || !tab.active || tab.openerTabId != null) return;
  if ((tab.url || tab.pendingUrl) && !explicit(tab)) return;

  const order = ++sequence;
  if (explicit(tab)) confirmed.set(tab.id, order);
  collapse(tab, order, Date.now()).catch(err =>
    console.warn('Не удалось переключить Табло', err.message));
});

async function collapse(original, order, start) {
  const {id, windowId} = original;
  for (const delay of [0, 20, 60, 130, 240]) {
    if (delay) await wait(delay);
    if (Date.now() - start > 1800) return;
    const tabs = await chrome.tabs.query({windowId});
    const fresh = tabs.find(t => t.id === id);
    if (!ordinary(fresh) || !sameSpace(original, fresh) || fresh.openerTabId != null) return;
    if (fresh.url || fresh.pendingUrl) {
      if (!explicit(fresh)) return;
      confirmed.set(id, order);
    }
    if (confirmed.get(id) !== order || !tableau(fresh, true)) continue;

    // Use an older tab even when several click handlers overlap.
    const keep = tabs.filter(t => t.id !== id && sameSpace(t, fresh) &&
      (confirmed.get(t.id) || 0) < order && tableau(t))
      .sort((a,b) => (confirmed.get(a.id) || 0) - (confirmed.get(b.id) || 0)
        || recent(a,b))[0];
    if (!keep) return;
    if (fresh.active) await chrome.tabs.update(keep.id, {active:true});

    const [old, duplicate] = await Promise.all([safeGet(keep.id), safeGet(id)]);
    if (!tableau(old) || !tableau(duplicate, true) || !sameSpace(original, old) ||
        !sameSpace(original, duplicate) || duplicate.active || duplicate.highlighted ||
        duplicate.openerTabId != null || confirmed.get(id) !== order ||
        Date.now() - start > 1800) return;
    await chrome.tabs.remove(id);
    return;
  }
}

// Alt+T and the toolbar button work even if no native creation event arrives.
async function returnToTab(windowId) {
  const tabs = await chrome.tabs.query({windowId});
  const active = tabs.find(t => t.active);
  const candidates = tabs.filter(t => (!active || sameSpace(t, active)) && tableau(t)).sort(recent);
  for (const candidate of candidates) {
    const current = await safeGet(candidate.id);
    if (!tableau(current) || !sameSpace(candidate, current)) continue;
    if (!current.active) await chrome.tabs.update(current.id, {active:true});
    return;
  }
  await chrome.tabs.create({windowId, active:true, url:'chrome://ntp/'});
}

chrome.action.onClicked.addListener(tab => {
  if (!tab || tab.incognito || !(tab.windowId >= 0)) return;
  const id = tab.windowId;
  if (manual.has(id)) return manual.get(id);
  const task = returnToTab(id)
    .catch(error => console.warn('Не удалось открыть вкладку',error.message))
    .finally(() => manual.delete(id));
  manual.set(id,task);
  return task;
});

chrome.commands.onCommand.addListener(command => {
  if (command === 'open-draft') return chrome.runtime.openOptionsPage();
});
