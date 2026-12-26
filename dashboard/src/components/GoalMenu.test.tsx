// The goal menu: ticked goals narrow the tree and the timeline, and stay
// ticked across tabs and reloads.
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { PROJECT_ID } from '../lib/tree.ts';
import { mockApi, projectRoutes } from '../test/api.ts';
import { B1, entry, G1, item, P_BACKLOG, sampleTree } from '../test/fixtures.ts';
import { mockReactFlowDom } from '../test/reactFlow.ts';
import { renderApp } from '../test/renderApp.tsx';

const G3 = 'goal-3';

function shownNode(id: string) {
  return document.querySelector(`.react-flow__node[data-id="${id}"]`);
}

async function openMenu() {
  fireEvent.click(await screen.findByRole('button', { name: /^Goals:/ }));
  return within(await screen.findByRole('region', { name: 'Goals to show' }));
}

describe('the goal menu', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
    mockReactFlowDom();
    const nodes = [...sampleTree(), entry(item(G3, 'goal', null), 0)];
    mockApi(
      projectRoutes({
        '/projects/x/tree': { project: 'x', nodes, blocked: [], truncated: false },
        '/projects/x/timetable': { project: 'x', today: '2026-12-26', entries: [] },
      }),
    );
  });

  it('shows the ticked goals only, and all of them again', async () => {
    renderApp('/x/tree');
    await waitFor(() => {
      expect(shownNode(P_BACKLOG)).not.toBeNull();
    });
    const menu = await openMenu();
    fireEvent.click(menu.getByRole('checkbox', { name: /goal-1/ }));
    await waitFor(() => {
      expect(shownNode(P_BACKLOG)).toBeNull();
    });
    expect(shownNode(PROJECT_ID)).toBeNull();
    expect(shownNode(G1)).not.toBeNull();
    expect(shownNode(G3)).toBeNull();
    fireEvent.click(menu.getByRole('checkbox', { name: /goal-3/ }));
    await waitFor(() => {
      expect(shownNode(G3)).not.toBeNull();
    });
    expect(shownNode(G1)).not.toBeNull();
    fireEvent.click(menu.getByRole('button', { name: 'All goals' }));
    await waitFor(() => {
      expect(shownNode(PROJECT_ID)).not.toBeNull();
    });
  });

  it('searches, and lists finished goals on request', async () => {
    renderApp('/x/tree');
    const menu = await openMenu();
    await menu.findByRole('checkbox', { name: /goal-1/ });
    expect(menu.queryByRole('checkbox', { name: /goal-2/ })).toBeNull();
    fireEvent.click(menu.getByLabelText('Show finished goals'));
    expect(menu.getByRole('checkbox', { name: /goal-2/ })).toBeInTheDocument();
    fireEvent.change(menu.getByLabelText('Search goals'), {
      target: { value: 'GOAL-3' },
    });
    expect(menu.queryByRole('checkbox', { name: /goal-1/ })).toBeNull();
    expect(menu.getByRole('checkbox', { name: /goal-3/ })).toBeInTheDocument();
  });

  it('keeps the choice on the timeline and after a reload', async () => {
    renderApp('/x/tree');
    const menu = await openMenu();
    fireEvent.click(await menu.findByRole('checkbox', { name: /goal-3/ }));
    fireEvent.click(screen.getByRole('link', { name: 'Timeline' }));
    const rows = within(await screen.findByRole('list', { name: 'Timeline' }));
    expect(rows.getAllByRole('listitem')).toHaveLength(1);
    cleanup();
    renderApp('/x/tree');
    expect(
      await screen.findByRole('button', { name: /Goals: 1 selected/ }),
    ).toBeInTheDocument();
  });

  it('ends a focus, which would hide the choice', async () => {
    renderApp(`/x/tree?focus=${encodeURIComponent(B1)}`);
    await screen.findByText(/^Focus:/);
    const menu = await openMenu();
    fireEvent.click(await menu.findByRole('checkbox', { name: /goal-3/ }));
    await waitFor(() => {
      expect(screen.queryByText(/^Focus:/)).toBeNull();
    });
  });

  it('closes on Escape and on a press elsewhere', async () => {
    renderApp('/x/tree');
    await openMenu();
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('region', { name: 'Goals to show' })).toBeNull();
    await openMenu();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole('region', { name: 'Goals to show' })).toBeNull();
  });

  it.each([
    ['not a goal', 'nonsense,,goal-x'],
    ['a goal that is gone', 'goal-99'],
  ])('ignores a stored value naming %s', async (_name, stored) => {
    window.localStorage.setItem('xoot:goals:x', stored);
    renderApp('/x/tree');
    expect(await screen.findByRole('button', { name: /Goals: all/ })).toBeVisible();
  });

  it('is only on the tabs it narrows', async () => {
    renderApp('/x/lanes');
    await screen.findByRole('heading', { name: 'Lanes' });
    expect(screen.queryByRole('button', { name: /^Goals:/ })).toBeNull();
  });
});
