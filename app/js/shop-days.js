// Days on which shops must be closed by law. Only checked years are here; other years are never guessed.
import { addDays, dayAfterPreposition } from './dates.js';

const DAYS = {
  '2026-12-24': 'half', '2026-12-25': 'closed', '2026-12-26': 'closed',
  '2027-01-01': 'closed', '2027-03-26': 'closed', '2027-03-28': 'closed',
  '2027-12-24': 'half', '2027-12-25': 'closed', '2027-12-26': 'closed',
};
export const KNOWN_TO = '2027-12-31';

/** "closed", "half" (open until 12:00 at the latest) or null. */
export const shopDay = (day) => DAYS[day] ?? null;

export function nextOpen(day) {
  let next = addDays(day, 1);
  while (shopDay(next) === 'closed') next = addDays(next, 1);
  return next;
}

/** What he should know before he leaves home; null on ordinary days. */
export function closedText(today) {
  const again = `Otvoriť môžu od ${dayAfterPreposition(nextOpen(today))}.`;
  if (shopDay(today) === 'closed') return { title: 'Dnes sú obchody zo zákona zatvorené.', detail: again };
  if (shopDay(today) === 'half') return { title: 'Dnes môžu byť obchody otvorené najviac do 12:00.', detail: again };
  const tomorrow = addDays(today, 1);
  if (shopDay(tomorrow) === 'closed') return { title: 'Zajtra sú obchody zo zákona zatvorené.', detail: `Otvoriť môžu od ${dayAfterPreposition(nextOpen(tomorrow))}.` };
  if (shopDay(tomorrow) === 'half') return { title: 'Zajtra môžu byť obchody otvorené najviac do 12:00.', detail: 'Niektoré zatvoria aj skôr.' };
  return null;
}

/** The next closed or shortened days, for the answer about holidays. */
export const comingDays = (today, count = 4) =>
  Object.keys(DAYS).filter((day) => day >= today).sort().slice(0, count).map((day) => ({ day, kind: DAYS[day] }));
