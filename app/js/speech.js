// "Prečítať nahlas": shown only while the phone really has a Slovak voice.
import { button } from './ui.js';
import { pickVoice } from './speech-text.js';

const synth = globalThis.speechSynthesis ?? null;
let run = 0;
let onStop = null; // the button that is reading now
let queue = []; // kept, because Chrome drops the events of forgotten utterances

export function stopSpeaking() {
  run += 1;
  queue = [];
  const tell = onStop;
  onStop = null;
  tell?.();
  synth?.cancel();
}

/** `sentences` is a function, so the text is made at the moment of pressing. */
export function speechButton(sentences) {
  const holder = document.createElement('div');
  holder.hidden = true;
  if (!synth || typeof SpeechSynthesisUtterance === 'undefined') return holder;
  let speaking = false;

  const start = button('Prečítať nahlas', 'speaker', () => speak(), { class: 'quiet wide' });
  const stop = button('Zastaviť čítanie', 'stop', () => { stopSpeaking(); show(false); }, { class: 'quiet wide' });
  holder.append(start);

  function show(on) {
    if (speaking === on) return;
    speaking = on;
    holder.toggleAttribute('data-reading', on);
    const hadFocus = holder.contains(document.activeElement);
    holder.replaceChildren(on ? stop : start);
    if (hadFocus) holder.firstChild.focus({ preventScroll: true });
  }

  function speak() {
    const voice = pickVoice(synth.getVoices());
    if (!voice) return;
    stopSpeaking();
    const mine = run;
    const parts = sentences();
    queue = [];
    const finish = () => { if (mine === run) show(false); };
    show(true);
    onStop = () => show(false);
    parts.forEach((text, index) => {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.voice = voice;
      utterance.lang = voice.lang;
      utterance.rate = 0.9;
      utterance.onerror = finish;
      if (index === parts.length - 1) utterance.onend = finish;
      queue.push(utterance);
      synth.speak(utterance);
    });
  }

  function refresh() {
    if (!holder.isConnected && seen) {
      synth.removeEventListener('voiceschanged', refresh);
      return;
    }
    holder.hidden = !pickVoice(synth.getVoices());
  }
  let seen = false;
  synth.addEventListener('voiceschanged', refresh);
  refresh();
  queueMicrotask(() => { seen = true; });
  return holder;
}
