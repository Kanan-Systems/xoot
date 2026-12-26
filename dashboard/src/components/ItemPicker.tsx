// Chooses one open item of the project, grouped by kind.
import type { ItemSummary } from '../api/types.gen.ts';
import { KIND, KINDS } from '../lib/display.ts';
import { optionLabel } from '../lib/itemRules.ts';

interface ItemPickerProps {
  label: string;
  value: string;
  items: readonly ItemSummary[];
  onChange: (key: string) => void;
}

export function ItemPicker({ label, value, items, onChange }: ItemPickerProps) {
  return (
    <label className="field">
      <span>{label}</span>
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        <option value="">Choose an item</option>
        {KINDS.map((kind) => {
          const listed = items.filter((item) => item.kind === kind);
          return listed.length === 0 ? null : (
            <optgroup key={kind} label={KIND[kind].label}>
              {listed.map((item) => (
                <option key={item.key} value={item.key}>
                  {optionLabel(item)}
                </option>
              ))}
            </optgroup>
          );
        })}
      </select>
    </label>
  );
}
