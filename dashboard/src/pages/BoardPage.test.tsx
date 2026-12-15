// The board tab: seats with unread counts and Free seat, goal relations in
// words, message threads with read state and bodies as text, and an empty
// board that says how to start. Viewing writes nothing.
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { BoardView } from '../api/types.gen.ts';
import { mockApi, projectRoutes, requests, writeError } from '../test/api.ts';
import { renderApp } from '../test/renderApp.tsx';

const BODY = '<script>alert(1)</script>\n  kept as text';
const HOLDER = 'a1b2c3d4e5f6';

function boardView(): BoardView {
  const seat = {
    client: 'code',
    joined_at: '2026-12-15T10:00:00.000000Z',
    left_at: null,
    holder: HOLDER,
  };
  return {
    project: 'x',
    seats: [
      {
        ...seat,
        id: 1,
        label: 'backend',
        goal: 'goal-1',
        goal_title: 'API',
        unread: 0,
      },
      {
        ...seat,
        id: 2,
        label: 'frontend',
        goal: 'goal-2',
        goal_title: 'UI',
        unread: 2,
      },
      {
        ...seat,
        id: 3,
        label: 'docs',
        goal: 'goal-2',
        goal_title: 'UI',
        unread: 0,
        left_at: '2026-12-15T12:00:00.000000Z',
      },
    ],
    relations: [
      {
        from_goal: 'goal-2',
        from_title: 'UI',
        to_goal: 'goal-1',
        to_title: 'API',
        kind: 'shares_contract',
        reason: 'the /items response shape',
        by: 'frontend',
        created_at: '2026-12-15T10:05:00.000000Z',
      },
    ],
    messages: [
      {
        id: 3,
        sender: 'frontend',
        to: 'backend',
        reply_to: 1,
        title: 'ack, will adapt',
        body: 'ok',
        sent_at: '2026-12-15T11:30:00.000000Z',
        read_by: [],
        unread_by: [],
      },
      {
        id: 2,
        sender: 'backend',
        to: 'all',
        reply_to: null,
        title: 'deploy at noon',
        body: 'heads up',
        sent_at: '2026-12-15T11:00:00.000000Z',
        read_by: [],
        unread_by: ['frontend'],
      },
      {
        id: 1,
        sender: 'backend',
        to: 'frontend',
        reply_to: null,
        title: 'items gained a field',
        body: BODY,
        sent_at: '2026-12-15T10:30:00.000000Z',
        read_by: [{ label: 'frontend', read_at: '2026-12-15T10:45:00.000000Z' }],
        unread_by: [],
      },
    ],
    older: 4,
  };
}

function setup(overrides: Record<string, unknown> = {}) {
  return mockApi(projectRoutes({ '/projects/x/board': boardView(), ...overrides }));
}

describe('the board view', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists active seats with unread counts and folds the left ones', async () => {
    setup();
    renderApp('/x/board');
    const table = await screen.findByRole('table');
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows.map((row) => row.textContent)).toEqual([
      'backendAPI (goal-1)code2026-12-15 10:000Free seat',
      'frontendUI (goal-2)code2026-12-15 10:002Free seat',
    ]);
    const left = screen.getByRole('button', { name: /Left seats \(1\)/ });
    fireEvent.click(left);
    expect(screen.getByText(/left 2026-12-15 12:00/).textContent).toContain('docs');
  });

  it('says how goals relate, in words, with the reason', async () => {
    setup();
    renderApp('/x/board');
    const section = await screen.findByRole('region', { name: 'Goal relations' });
    expect(section.textContent).toContain(
      'UI (goal-2) shares a contract with API (goal-1)',
    );
    expect(section.textContent).toContain('the /items response shape');
    expect(section.textContent).toContain('by frontend');
  });

  it('threads replies, shows read state, and counts older messages', async () => {
    setup();
    renderApp('/x/board');
    const section = await screen.findByRole('region', { name: 'Messages' });
    const titles = [...section.querySelectorAll('.message-title')].map(
      (node) => node.textContent,
    );
    // The thread with the newest message first; the reply under its parent.
    expect(titles).toEqual([
      'items gained a field',
      'ack, will adapt',
      'deploy at noon',
    ]);
    const replies = within(section).getByRole('list', { name: 'Replies to #1' });
    expect(replies.textContent).toContain('ack, will adapt');
    expect(section.textContent).toContain('Read by frontend (2026-12-15 10:45)');
    expect(section.textContent).toContain('Unread by frontend');
    expect(section.textContent).toContain('4 older messages are not shown.');
  });

  it('opens a body as plain text', async () => {
    setup();
    renderApp('/x/board');
    const message = await screen.findByText('items gained a field');
    const item = message.closest('li');
    if (item === null) {
      throw new Error('no message item');
    }
    // The first is its own; the replies nested in the same item have theirs.
    const [own] = within(item).getAllByRole('button', { name: /Message/ });
    if (own === undefined) {
      throw new Error('no Message button');
    }
    fireEvent.click(own);
    const body = item.querySelector('pre.body');
    expect(body?.textContent).toBe(BODY);
    expect(document.querySelector('script')).toBeNull();
  });

  it('frees a seat after confirming, sending the holder it showed', async () => {
    const fetchMock = setup({
      'POST /projects/x/board/seats/2/free': boardView(),
    });
    renderApp('/x/board');
    fireEvent.click(await screen.findByRole('button', { name: 'Free seat frontend' }));
    expect(requests(fetchMock, 'POST')).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: 'Free' }));
    await screen.findByText('Freed seat frontend.');
    const [sent] = requests(fetchMock, 'POST');
    expect(sent?.path).toBe('/projects/x/board/seats/2/free');
    expect(sent?.body).toEqual({ holder: HOLDER });
  });

  it('shows why a seat could not be freed and keeps the panel open', async () => {
    setup({
      'POST /projects/x/board/seats/2/free': writeError(
        409,
        'SeatChangedError',
        'SeatChangedError: seat frontend is now held by another conversation; reload',
      ),
    });
    renderApp('/x/board');
    fireEvent.click(await screen.findByRole('button', { name: 'Free seat frontend' }));
    fireEvent.click(screen.getByRole('button', { name: 'Free' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('held by another conversation');
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy();
  });

  it('cancelling sends nothing', async () => {
    const fetchMock = setup();
    renderApp('/x/board');
    fireEvent.click(await screen.findByRole('button', { name: 'Free seat backend' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Free' })).toBeNull();
    });
    expect(requests(fetchMock, 'POST')).toEqual([]);
  });

  it('explains how to start on an empty board', async () => {
    setup({
      '/projects/x/board': {
        project: 'x',
        seats: [],
        relations: [],
        messages: [],
        older: 0,
      },
    });
    renderApp('/x/board');
    expect(await screen.findByText(/Nobody has used the board yet/)).toBeTruthy();
    expect(screen.queryByRole('table')).toBeNull();
  });
});
