/**
 * Offline Action Queue (Part N.6) — queues mutations taken offline so they
 * sync automatically when connectivity returns.
 *
 * Uses localStorage (simple, universally supported). In production this could
 * be IndexedDB for larger payloads (e.g. scan images), but the architecture
 * is the same: queue → listen for online → flush → notify.
 *
 * Each queued action is a deferred API call: { id, method, url, data, label }
 * The flush replays them in order and emits events so the UI can update.
 */

const QUEUE_KEY = "croptech.offline_queue";
const EVENT_SYNC = "croptech:sync";

function readQueue() {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]");
  } catch {
    return [];
  }
}

function writeQueue(items) {
  localStorage.setItem(QUEUE_KEY, JSON.stringify(items));
  window.dispatchEvent(new CustomEvent(EVENT_SYNC, { detail: { count: items.length } }));
}

export function getQueuedActions() {
  return readQueue();
}

export function enqueueAction(method, url, data = null, label = null) {
  const items = readQueue();
  const action = {
    id: `act_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    method,
    url,
    data,
    label,
    queued_at: new Date().toISOString(),
  };
  items.push(action);
  writeQueue(items);
  return action;
}

export function dequeueAction(id) {
  const items = readQueue().filter((a) => a.id !== id);
  writeQueue(items);
}

export function clearQueue() {
  writeQueue([]);
}

/**
 * Flush the queue — replay all queued actions via the provided api client.
 * Returns { succeeded, failed }.
 */
export async function flushQueue(api) {
  const items = readQueue();
  if (items.length === 0) return { succeeded: 0, failed: 0 };

  let succeeded = 0;
  let failed = 0;
  const remaining = [];

  for (const action of items) {
    try {
      const config = { method: action.method, url: action.url };
      if (action.data) config.data = action.data;
      await api(config);
      succeeded++;
    } catch (e) {
      // If it's a network error, keep it in the queue for next attempt
      if (e.code === "ERR_NETWORK" || !e.response) {
        remaining.push(action);
      }
      failed++;
    }
  }

  writeQueue(remaining);
  return { succeeded, failed, remaining: remaining.length };
}

/**
 * Is the browser currently online?
 */
export function isOnline() {
  return navigator.onLine;
}

/**
 * Start listening for online/offline events. Returns a cleanup function.
 * When connectivity returns, automatically flushes the queue.
 */
export function startOfflineSync(api, onSync) {
  const handleOnline = async () => {
    const result = await flushQueue(api);
    if (onSync) onSync(result);
  };

  window.addEventListener("online", handleOnline);

  // If we're already online but have a queue (e.g. page reload), flush
  if (navigator.onLine && getQueuedActions().length > 0) {
    handleOnline();
  }

  return () => {
    window.removeEventListener("online", handleOnline);
  };
}
