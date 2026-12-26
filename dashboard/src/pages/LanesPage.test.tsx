// The lanes tab: what each lane is on, queue edits sent as the whole queue
// with the lane as it was seen, pausing, and refusals shown in the lane.
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { mockApi, projectRoutes, requests, writeError } from '../test/api.ts';
import { B1, G1, P_BACKLOG } from '../test/fixtures.ts';
import { laneView, SEEN } from '../test/planning.ts';
import { renderApp } from '../test/renderApp.tsx';

function setup(lane = laneView(), overrides: Record<string, unknown> = {}) {
  const view = { project: 'x', lanes: [lane] };
  const fetchMock = mockApi(
    projectRoutes({
      '/projects/x/lanes': view,
      'PATCH /projects/x/lanes/lane1': view,
      ...overrides,
    }),
  );
  renderApp('/x/lanes');
  return fetchMock;
}

async function lane(): Promise<HTMLElement> {
  return screen.findByRole('region', { name: 'lane1' });
}

async function sent(fetchMock: ReturnType<typeof mockApi>, body: unknown) {
  await waitFor(() => {
    expect(requests(fetchMock, 'PATCH').map((r) => r.body)).toEqual([body]);
  });
}

describe('the lanes tab', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows now, next, progress and unread messages', async () => {
    setup();
    const shown = within(await lane());
    expect(shown.getByText('1 of 2 done · 1 open backlog')).toBeInTheDocument();
    expect(shown.getByText('2 unread')).toBeInTheDocument();
    expect(shown.getByText('nothing unread')).toBeInTheDocument();
    expect(shown.getAllByRole('link')[0]).toHaveTextContent(`title of ${B1} ${B1}`);
  });

  it('says when the queue is used up', async () => {
    setup(laneView({ steps: [], queue: [], progress: null }));
    expect(within(await lane()).getByText(/queue is used up/)).toBeInTheDocument();
  });

  it('says how to create the first lane', async () => {
    setup(laneView(), { '/projects/x/lanes': { project: 'x', lanes: [] } });
    expect(await screen.findByText(/xoot lane set lane1/)).toBeInTheDocument();
  });

  it('moves an item with the whole new queue', async () => {
    const fetchMock = setup();
    const shown = within(await lane());
    fireEvent.click(shown.getByRole('button', { name: `Move ${B1} up` }));
    fireEvent.click(shown.getByRole('button', { name: `Move ${B1} down` }));
    await sent(fetchMock, { seen: SEEN, queue: [G1, B1] });
  });

  it('takes an item off', async () => {
    const fetchMock = setup();
    fireEvent.click(
      within(await lane()).getByRole('button', { name: `Take ${B1} off the queue` }),
    );
    await sent(fetchMock, { seen: SEEN, queue: [G1] });
  });

  it('adds an open item that is not queued yet', async () => {
    const fetchMock = setup();
    const shown = within(await lane());
    fireEvent.click(shown.getByRole('button', { name: /Add to queue/ }));
    const select = shown.getByLabelText('Item');
    await waitFor(() => {
      expect(within(select).getAllByRole('option').length).toBeGreaterThan(1);
    });
    const keys = within(select)
      .getAllByRole<HTMLOptionElement>('option')
      .map((option) => option.value);
    expect(keys).toContain(P_BACKLOG);
    expect(keys).not.toContain(B1);
    expect(keys).not.toContain('backlog-2');
    fireEvent.change(select, { target: { value: P_BACKLOG } });
    fireEvent.click(shown.getByRole('button', { name: 'Add at the end' }));
    await sent(fetchMock, { seen: SEEN, queue: [B1, G1, P_BACKLOG] });
    await waitFor(() => {
      expect(shown.queryByLabelText('Item')).toBeNull();
    });
  });

  it('pauses a lane', async () => {
    const fetchMock = setup();
    fireEvent.click(within(await lane()).getByRole('button', { name: 'Pause lane1' }));
    await sent(fetchMock, { seen: SEEN, enabled: false });
  });

  it('shows a refusal in the lane', async () => {
    const message = 'lane1 was changed since you loaded it; look at it again first';
    setup(laneView(), {
      'PATCH /projects/x/lanes/lane1': writeError(409, 'LaneChangedError', message),
    });
    fireEvent.click(within(await lane()).getByRole('button', { name: 'Pause lane1' }));
    expect(await within(await lane()).findByRole('alert')).toHaveTextContent(message);
  });
});
