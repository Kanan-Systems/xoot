// The Timeline tab's arithmetic: calendar days to pixels, the calendar's two
// header rows, what a drag does to an item's dates, and what an entry says
// in words. Dates are plain YYYY-MM-DD days, counted in UTC so no time zone
// shifts them.
import type { TimeEntry, TimeStatus } from '../api/types.gen.ts';
import type { Glyph } from './display.ts';

const DAY_MS = 86_400_000;
const MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
] as const;

export const TIME_STATUS: Record<TimeStatus, Glyph> = {
  late: { icon: '!', label: 'Late' },
  due_soon: { icon: '◔', label: 'Due soon' },
  on_track: { icon: '▶', label: 'On track' },
  planned: { icon: '○', label: 'Planned' },
  met: { icon: '✓', label: 'Met' },
  missed: { icon: '✕', label: 'Missed' },
  dropped: { icon: '–', label: 'Dropped' },
};

export function dayNumber(day: string): number {
  return Math.round(Date.parse(`${day}T00:00:00Z`) / DAY_MS);
}

export function isoDay(day: number): string {
  return new Date(day * DAY_MS).toISOString().slice(0, 10);
}

export type Zoom = 'weeks' | 'months' | 'quarters';

// Pixels per day, and how many days ahead of today the calendar reaches at
// least, enough to fill a wide window.
const SCALE: Record<Zoom, { pixels: number; ahead: number }> = {
  weeks: { pixels: 26, ahead: 70 },
  months: { pixels: 9, ahead: 200 },
  quarters: { pixels: 3, ahead: 600 },
};

export const ZOOMS: readonly { value: Zoom; label: string }[] = [
  { value: 'weeks', label: 'Weeks' },
  { value: 'months', label: 'Months' },
  { value: 'quarters', label: 'Quarters' },
];

// One cell of a header row: where it starts, how wide it is, what it says.
export interface Cell {
  key: string;
  left: number;
  width: number;
  label: string;
}

export interface Calendar {
  pixels: number;
  width: number;
  // The left edge of a day.
  x: (day: string) => number;
  // The day under a distance from the calendar's left edge.
  dayAt: (x: number) => string;
  major: Cell[];
  minor: Cell[];
}

function monthStart(index: number): number {
  return Math.round(Date.UTC(Math.floor(index / 12), index % 12, 1) / DAY_MS);
}

function monthIndex(day: number): number {
  const date = new Date(day * DAY_MS);
  return date.getUTCFullYear() * 12 + date.getUTCMonth();
}

function monthName(index: number): string {
  return MONTHS[index % 12] ?? '';
}

interface Span {
  from: number;
  to: number;
  label: string;
}

// Runs of months, such as quarters: every so many months from January.
function monthSpans(
  from: number,
  to: number,
  months: number,
  label: (index: number) => string,
): Span[] {
  const spans: Span[] = [];
  const first = monthIndex(from);
  for (let index = first - (first % months); monthStart(index) < to; index += months) {
    spans.push({
      from: Math.max(from, monthStart(index)),
      to: Math.min(to, monthStart(index + months)),
      label: label(index),
    });
  }
  return spans;
}

// Weeks from Monday, each labelled with its Monday's day of the month.
function weekSpans(from: number, to: number): Span[] {
  const spans: Span[] = [];
  // Day 4 (1970-01-05) was a Monday.
  for (let day = from - ((((from - 4) % 7) + 7) % 7); day < to; day += 7) {
    if (day >= from) {
      const label = String(new Date(day * DAY_MS).getUTCDate());
      spans.push({ from: day, to: Math.min(to, day + 7), label });
    }
  }
  return spans;
}

function daySpans(from: number, to: number): Span[] {
  return Array.from({ length: to - from }, (_, offset) => ({
    from: from + offset,
    to: from + offset + 1,
    label: String(new Date((from + offset) * DAY_MS).getUTCDate()),
  }));
}

function headers(zoom: Zoom, from: number, to: number): [Span[], Span[]] {
  const year = (index: number) => String(Math.floor(index / 12));
  if (zoom === 'quarters') {
    return [
      monthSpans(from, to, 3, (i) => `Q${String((i % 12) / 3 + 1)} ${year(i)}`),
      monthSpans(from, to, 1, monthName),
    ];
  }
  const months = monthSpans(from, to, 1, (i) => `${monthName(i)} ${year(i)}`);
  return [months, zoom === 'weeks' ? daySpans(from, to) : weekSpans(from, to)];
}

// A calendar from the start of a month to the end of one, wide enough for
// every date and today.
export function calendar(
  entries: readonly TimeEntry[],
  today: string,
  zoom: Zoom,
): Calendar {
  const { pixels, ahead } = SCALE[zoom];
  const now = dayNumber(today);
  const days = entries.flatMap((entry) => [
    dayNumber(entry.start ?? entry.due),
    dayNumber(entry.due),
  ]);
  const from = monthStart(monthIndex(Math.min(now, ...days) - 7));
  const last = Math.max(now + ahead, ...days.map((day) => day + 30));
  const to = monthStart(monthIndex(last) + 1);
  const cells = (spans: Span[]): Cell[] =>
    spans.map((span) => ({
      key: isoDay(span.from),
      left: (span.from - from) * pixels,
      width: (span.to - span.from) * pixels,
      label: span.label,
    }));
  const [major, minor] = headers(zoom, from, to);
  return {
    pixels,
    width: (to - from) * pixels,
    x: (day) => (dayNumber(day) - from) * pixels,
    dayAt: (x) => isoDay(from + Math.floor(x / pixels)),
    major: cells(major),
    minor: cells(minor),
  };
}

export interface Dates {
  start: string | null;
  due: string;
}

export type Grip = 'move' | 'start' | 'due';

// An item's dates after its line, or one end of it, was dragged some days.
// An end stops at the other end: a line is at least one day long.
export function dragged({ start, due }: Dates, grip: Grip, days: number): Dates {
  const shift = (day: string) => isoDay(dayNumber(day) + days);
  if (start === null) {
    return { start, due: shift(due) };
  }
  switch (grip) {
    case 'move':
      return { start: shift(start), due: shift(due) };
    case 'start':
      return { start: shift(start) > due ? due : shift(start), due };
    case 'due':
      return { start, due: shift(due) < start ? start : shift(due) };
  }
}

export function sameDates(a: Dates, b: Dates): boolean {
  return a.start === b.start && a.due === b.due;
}

export function datesText({ start, due }: Dates): string {
  return start === null ? `Due ${due}` : `${start} to ${due}`;
}

export function isClosed(entry: TimeEntry): boolean {
  return ['met', 'missed', 'dropped'].includes(entry.status);
}

function days(count: number): string {
  return count === 1 ? '1 day' : `${String(count)} days`;
}

// How the date stands: "12 days left", "due today", "3 days late".
export function standing(entry: TimeEntry): string {
  if (entry.status === 'dropped') {
    return 'dropped';
  }
  if (entry.done_on !== null) {
    return `done ${entry.done_on}`;
  }
  const left = entry.days_left ?? 0;
  if (left === 0) {
    return 'due today';
  }
  return left < 0 ? `${days(-left)} late` : `${days(left)} left`;
}

// "moved 2 times, first 2027-01-10", or null while the first date holds.
export function movedText(entry: TimeEntry): string | null {
  if (entry.moves === 0) {
    return null;
  }
  const times = entry.moves === 1 ? 'once' : `${String(entry.moves)} times`;
  return `moved ${times}, first ${entry.first_due}`;
}

// Everything the chart shows about an entry, as short lines.
export function entryLines(entry: TimeEntry): string[] {
  return [
    `${TIME_STATUS[entry.status].label}, ${standing(entry)}`,
    datesText(entry),
    entry.progress,
    movedText(entry),
    entry.later_than === null ? null : `due after ${entry.later_than}, which holds it`,
  ].filter((line) => line !== null);
}

// Why these dates cannot be saved, or null when they can.
export function datesProblem(start: string, due: string): string | null {
  if (due === '') {
    return 'A due date is required.';
  }
  return start !== '' && start > due ? 'The start is after the due date.' : null;
}
