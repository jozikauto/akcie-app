// Personal data on the phone. Works on (without saving) when the phone refuses storage.
export const PREFIX = 'akcie.';

/** `getStorage` returns window.localStorage; even touching it may throw. */
export function createStorage(getStorage) {
  const memory = new Map();
  let failed = false;
  let readable = true;

  function real() {
    try {
      return getStorage() ?? null;
    } catch {
      return null;
    }
  }

  return {
    /** Can saved data be read at all? */
    get readable() { return readable; },
    /** Did the last attempt to save fail? */
    get failed() { return failed; },

    read(name) {
      if (memory.has(name)) return structuredClone(memory.get(name));
      let raw;
      try {
        raw = real().getItem(PREFIX + name);
        readable = true;
      } catch {
        readable = false;
        return null;
      }
      if (raw === null) return null;
      try {
        return JSON.parse(raw);
      } catch {
        return null;
      }
    },

    write(name, value) {
      try {
        real().setItem(PREFIX + name, JSON.stringify(value));
        memory.delete(name);
        failed = memory.size > 0;
        return true;
      } catch {
        // Kept until the app closes; the screen says so.
        memory.set(name, structuredClone(value));
        failed = true;
        return false;
      }
    },

    clear() {
      memory.clear();
      failed = false;
      try {
        const store = real();
        const keys = [];
        for (let i = 0; i < store.length; i += 1) keys.push(store.key(i));
        for (const key of keys) if (key?.startsWith(PREFIX)) store.removeItem(key);
        return true;
      } catch {
        return false;
      }
    },
  };
}
