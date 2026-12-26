// The timeline tab: goals and batches on a calendar, lines dragged to change
// dates, a day clicked to set one, the last change taken back, and dates in
// the item drawer.
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { mockApi, projectRoutes, requests, writeError } from '../test/api.ts';
import { B1, B2, G1 } from '../test/fixtures.ts';
import { dated } from '../test/planning.ts';
import { renderApp } from '../test/renderApp.tsx';

const LATE = dated(B1, {
  kind: 'batch',
  status: 'late',
  start: '2026-12-01',
  due: '2026-12-20',
  first_due: '2026-12-15',
  moves: 1,
  days_left: -6,
  progress: '1 of 2 done',
  later_than: G1,
});
const MET = dated('goal-2', { status: 'met', done_on: '2026-12-20', days_left: null });
// A month view draws a day this wide.
const DAY = 9;

function setup(path = '/x/timeline', overrides: Record<string, unknown> = {}) {
  const view = { project: 'x', today: '2026-12-26', entries: [LATE, MET] };
  const fetchMock = mockApi(
    projectRoutes({
      '/projects/x/timetable': view,
      [`PATCH /projects/x/timetable/${B1}`]: view,
      [`PATCH /projects/x/timetable/${B2}`]: view,
      ...overrides,
    }),
  );
  renderApp(path);
  return fetchMock;
}

function lastWrite(fetchMock: ReturnType<typeof mockApi>) {
  return requests(fetchMock, 'PATCH').at(-1);
}

async function bar() {
  return screen.findByRole('button', { name: new RegExp(`title of ${B1}: Late`) });
}

function drag(grip: Element, days: number) {
  const line = grip.closest('.tl-bar') ?? grip;
  fireEvent.pointerDown(grip, { button: 0, clientX: 100, pointerId: 1 });
  fireEvent.pointerMove(line, { clientX: 100 + days * DAY, pointerId: 1 });
  return line;
}

describe('the timeline tab', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
    // jsdom has no pointer capture.
    HTMLElement.prototype.setPointerCapture = () => undefined;
  });

  it('says in words what a line draws, also in its tooltip', async () => {
    setup();
    const line = await bar();
    const words = [
      'Late, 6 days late',
      '2026-12-01 to 2026-12-20',
      '1 of 2 done',
      'moved once, first 2026-12-15',
      `due after ${G1}, which holds it`,
    ];
    expect(line).toHaveAccessibleName(`title of ${B1}: ${words.join(', ')}`);
    expect(screen.queryByRole('tooltip')).toBeNull();
    fireEvent.mouseEnter(line);
    words.forEach((text) => {
      expect(screen.getByRole('tooltip')).toHaveTextContent(text);
    });
  });

  it('folds finished items until asked', async () => {
    setup();
    fireEvent.click(await screen.findByLabelText('Show finished (1)'));
    expect(
      screen.getByRole('button', { name: /goal-2: Met, done 2026-12-20/ }),
    ).toBeInTheDocument();
  });

  it('closes a goal and remembers it', async () => {
    setup();
    await bar();
    fireEvent.click(screen.getByRole('button', { name: `Batches of title of ${G1}` }));
    expect(screen.queryByRole('link', { name: `title of ${B1}` })).toBeNull();
    expect(window.localStorage.getItem('xoot:timeline-collapsed:x')).toContain(G1);
  });

  it('moves both dates with the line, and takes it back uncounted', async () => {
    const fetchMock = setup();
    fireEvent.pointerUp(drag(await bar(), 10));
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({
        start: '2026-12-11',
        due: '2026-12-30',
      });
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Undo' }));
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({
        start: '2026-12-01',
        due: '2026-12-20',
        undo: true,
      });
    });
  });

  it('changes one date by its end', async () => {
    const fetchMock = setup();
    const end = (await bar()).querySelector('.tl-grip-due');
    fireEvent.pointerUp(drag(end as Element, 2));
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({
        start: '2026-12-01',
        due: '2026-12-22',
      });
    });
  });

  it('drops nothing on Escape, and a press without a move opens the item', async () => {
    const fetchMock = setup();
    const line = drag(await bar(), 5);
    fireEvent.keyDown(document, { key: 'Escape' });
    fireEvent.pointerUp(line);
    expect(screen.queryByRole('complementary')).toBeNull();
    fireEvent.pointerUp(drag(line, 0));
    expect(await screen.findByRole('complementary')).toBeInTheDocument();
    expect(requests(fetchMock, 'PATCH')).toEqual([]);
  });

  it('gives an undated batch the day that was clicked', async () => {
    const fetchMock = setup();
    await bar();
    const track = screen.getByTitle(`Click a day to set when ${B2} is due`);
    // The calendar opens on 1 November: jsdom puts its left edge at 0.
    fireEvent.click(track, { clientX: 62 * DAY + 1 });
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({ start: null, due: '2027-01-02' });
    });
    expect(await screen.findByRole('button', { name: 'Undo' })).toBeInTheDocument();
  });

  it('says why a change was refused', async () => {
    setup('/x/timeline', {
      [`PATCH /projects/x/timetable/${B1}`]: writeError(422, 'PlanningError', 'no'),
    });
    fireEvent.pointerUp(drag(await bar(), 3));
    expect(await screen.findByRole('alert')).toHaveTextContent('no');
    expect(screen.queryByRole('button', { name: 'Undo' })).toBeNull();
  });

  it('switches between weeks, months and quarters', async () => {
    setup();
    await bar();
    expect(screen.getByRole('button', { name: 'Months' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Quarters' }));
    expect(screen.getByText('Q1 2027')).toBeInTheDocument();
  });
});

describe('dates in the item drawer', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  async function openForm(overrides: Record<string, unknown> = {}) {
    const fetchMock = setup(`/x/backlog?item=${encodeURIComponent(B1)}`, overrides);
    const drawer = within(await screen.findByRole('complementary'));
    fireEvent.click(await drawer.findByRole('button', { name: /Change due date/ }));
    return { fetchMock, drawer };
  }

  it('shows how the date stands', async () => {
    const { drawer } = await openForm();
    expect(drawer.getByText('(6 days late)')).toBeInTheDocument();
  });

  it('changes both dates, and an emptied start is sent as none', async () => {
    const { fetchMock, drawer } = await openForm();
    expect(drawer.getByLabelText('Due')).toHaveValue('2026-12-20');
    fireEvent.change(drawer.getByLabelText('Due'), { target: { value: '2027-01-05' } });
    fireEvent.change(drawer.getByLabelText('Start (optional)'), {
      target: { value: '' },
    });
    fireEvent.click(drawer.getByRole('button', { name: 'Save dates' }));
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({ due: '2027-01-05', start: null });
    });
  });

  it('refuses a start after the due date before sending', async () => {
    const { fetchMock, drawer } = await openForm();
    fireEvent.change(drawer.getByLabelText('Due'), { target: { value: '2026-11-01' } });
    fireEvent.click(drawer.getByRole('button', { name: 'Save dates' }));
    expect(drawer.getByRole('alert')).toHaveTextContent(/after the due date/);
    expect(requests(fetchMock, 'PATCH')).toEqual([]);
  });

  it('removes the dates', async () => {
    const { fetchMock, drawer } = await openForm();
    fireEvent.click(drawer.getByRole('button', { name: 'Remove dates' }));
    await waitFor(() => {
      expect(lastWrite(fetchMock)?.body).toEqual({ due: null });
    });
  });

  it('shows a refused change in the form', async () => {
    const { drawer } = await openForm({
      [`PATCH /projects/x/timetable/${B1}`]: writeError(422, 'PlanningError', 'no'),
    });
    fireEvent.click(drawer.getByRole('button', { name: 'Save dates' }));
    expect(await drawer.findByRole('alert')).toHaveTextContent('no');
  });
});
