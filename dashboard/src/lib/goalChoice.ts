// The goals a viewer chose to see, per project, in this browser only. The
// top bar's menu writes the choice; the tree and the timeline read it, so
// it is a small store of its own rather than one component's state. Storage
// may be blocked or hold anything: a bad value reads as no choice.
const GOAL_KEY = /^goal-\d+$/;
const listeners = new Set<() => void>();
// Holds the choice for this page when storage refuses it.
const unsaved = new Map<string, string>();

function storageKey(project: string): string {
  return `xoot:goals:${project}`;
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

// The stored choice as one comparable string; '' is every goal.
export function storedChoice(project: string): string {
  const held = unsaved.get(project);
  if (held !== undefined) {
    return held;
  }
  try {
    return window.localStorage.getItem(storageKey(project)) ?? '';
  } catch {
    return '';
  }
}

export function parseChoice(stored: string): string[] {
  return stored.split(',').filter((key) => GOAL_KEY.test(key));
}

export function chooseGoals(project: string, goals: readonly string[]): void {
  const text = goals.join(',');
  try {
    if (text === '') {
      window.localStorage.removeItem(storageKey(project));
    } else {
      window.localStorage.setItem(storageKey(project), text);
    }
    unsaved.delete(project);
  } catch {
    unsaved.set(project, text);
  }
  listeners.forEach((listener) => {
    listener();
  });
}

// A goal just created joins a choice, or it would be made and not seen.
export function includeGoal(project: string, goal: string): void {
  const chosen = parseChoice(storedChoice(project));
  if (chosen.length > 0 && !chosen.includes(goal)) {
    chooseGoals(project, [...chosen, goal]);
  }
}
