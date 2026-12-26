// Dragging a timeline line with the pointer: whole days only, shown while
// it moves, reported when it is let go. Escape takes it back. A press that
// never moved is a click.
import { useEffect, useState, type PointerEvent } from 'react';

import type { Grip } from '../lib/timeline.ts';

// Less than this is a shaky click, not a drag.
const SLACK = 4;

interface Drag {
  grip: Grip;
  from: number;
  days: number;
  moved: boolean;
}

interface BarDragOptions {
  pixels: number;
  onDrop: (grip: Grip, days: number) => void;
  onClick: () => void;
}

export function useBarDrag({ pixels, onDrop, onClick }: BarDragOptions) {
  const [drag, setDrag] = useState<Drag | null>(null);
  const dragging = drag !== null;
  useEffect(() => {
    if (!dragging) {
      return undefined;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setDrag(null);
      }
    };
    document.addEventListener('keydown', onKey, true);
    return () => {
      document.removeEventListener('keydown', onKey, true);
    };
  }, [dragging]);
  const grab = (grip: Grip) => (event: PointerEvent<HTMLElement>) => {
    if (event.button !== 0) {
      return;
    }
    // An end sits inside the line; only the innermost grip takes the press.
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    setDrag({ grip, from: event.clientX, days: 0, moved: false });
  };
  const handlers = {
    onPointerMove: (event: PointerEvent<HTMLElement>) => {
      if (drag !== null) {
        const by = event.clientX - drag.from;
        setDrag({
          ...drag,
          days: Math.round(by / pixels),
          moved: drag.moved || Math.abs(by) >= SLACK,
        });
      }
    },
    onPointerUp: () => {
      if (drag !== null) {
        setDrag(null);
        if (!drag.moved) {
          onClick();
        } else if (drag.days !== 0) {
          onDrop(drag.grip, drag.days);
        }
      }
    },
    onPointerCancel: () => {
      setDrag(null);
    },
  };
  return { drag: drag?.moved === true ? drag : null, grab, handlers };
}
