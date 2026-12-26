// Edits of a lane's queue, as the full list of keys the server stores.
export function moved(
  keys: readonly string[],
  index: number,
  by: -1 | 1,
): string[] | null {
  const key = keys[index];
  const other = keys[index + by];
  if (key === undefined || other === undefined) {
    return null;
  }
  const next = [...keys];
  next[index] = other;
  next[index + by] = key;
  return next;
}

export function without(keys: readonly string[], key: string): string[] {
  return keys.filter((queued) => queued !== key);
}
