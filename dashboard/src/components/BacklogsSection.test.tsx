// The backlog tab: one staircase of headings like the Decisions tab (goal,
// then batch indented under it, then the project backlog), each group a
// list collapsible from its heading, each row with title, key, state,
// actions, then found on, why and created; a row click opens the drawer.
import { fireEvent, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { storageKey } from '../lib/collapsed.ts';
import { backlogView, mockApi, projectRoutes, row } from '../test/api.ts';
import { renderApp } from '../test/renderApp.tsx';

describe('backlog groups', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
    mockApi(projectRoutes());
  });

  it('are grouped goal > batch, then the project backlog', async () => {
    renderApp('/x/backlog');
    const toggles = await screen.findAllByRole('button', { expanded: true });
    expect(toggles.map((toggle) => toggle.textContent)).toEqual([
      '▾ title of goal-1 goal-1 (2)',
      '▾ title of goal-1/batch-1 goal-1/batch-1 (1)',
      '▾ Project backlog (1)',
    ]);
    const tops = screen.getAllByRole('heading', { level: 2 });
    expect(tops.map((heading) => heading.textContent)).toEqual([
      '▾ title of goal-1 goal-1 (2)',
      '▾ Project backlog (1)',
    ]);
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent(
      'goal-1/batch-1',
    );
  });

  it('show each row as title, key, state, actions, then its facts', async () => {
    renderApp('/x/backlog');
    const list = await screen.findByRole('list', { name: 'Project backlog' });
    // Rows under a heading, not a separate boxed table per group.
    expect(screen.queryByRole('table')).toBeNull();
    const row = within(list).getByRole('listitem');
    const head = row.firstElementChild as HTMLElement;
    expect([...head.children].map((part) => part.textContent)).toEqual([
      '⚑ title of backlog-1',
      'backlog-1',
      '○ open',
      'Cover',
    ]);
    const facts = within(row)
      .getAllByRole('term')
      .map((term) => [term.textContent, term.nextElementSibling?.textContent]);
    expect(facts).toEqual([
      ['Found on', '—'],
      ['Why', 'why backlog-1'],
      ['Created', '2026-09-28 09:30'],
    ]);
  });

  it('indent a batch under its goal as the Decisions tab does', async () => {
    renderApp('/x/backlog');
    const batch = await screen.findByRole('heading', { level: 3 });
    const section = batch.closest('section');
    expect(section).toHaveClass('backlog-group', 'depth-3');
    expect(section?.parentElement?.closest('section')).toHaveClass(
      'backlog-group',
      'depth-2',
    );
  });

  it('hide and show the rows, toggling aria-expanded', async () => {
    renderApp('/x/backlog');
    const toggle = await screen.findByRole('button', { name: /Project backlog/ });
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('list', { name: 'Project backlog' })).toBeNull();
    expect(screen.getByRole('list', { name: 'title of goal-1' })).toBeInTheDocument();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('title of backlog-1')).toBeInTheDocument();
  });
});

describe('folding backlog groups', () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('Collapse all and Expand all set every heading at once', async () => {
    mockApi(projectRoutes());
    renderApp('/x/backlog');
    await screen.findAllByRole('button', { expanded: true });
    const heading = (name: RegExp) => screen.getByRole('button', { name });
    fireEvent.click(screen.getByRole('button', { name: 'Collapse all' }));
    expect(screen.queryAllByRole('button', { expanded: true })).toEqual([]);
    expect(heading(/goal-1 \(2\)/)).toHaveAttribute('aria-expanded', 'false');
    expect(heading(/Project backlog/)).toHaveAttribute('aria-expanded', 'false');
    // The batch heading sits inside its folded goal.
    expect(screen.queryByRole('button', { name: /batch-1 \(1\)/ })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Expand all' }));
    expect(screen.getAllByRole('button', { expanded: true })).toHaveLength(3);
    expect(heading(/batch-1 \(1\)/)).toHaveAttribute('aria-expanded', 'true');
    expect(localStorage.getItem(storageKey('x', 'backlog'))).toBe(
      JSON.stringify(['@project-backlog:open']),
    );
  });

  it('a long project backlog starts folded, and opening it is remembered', async () => {
    const items = Array.from({ length: 6 }, (_, i) =>
      row(`backlog-${String(i + 3)}`, 'project', null),
    );
    const view = { ...backlogView(), items: [...backlogView().items, ...items] };
    mockApi(projectRoutes({ '/projects/x/backlog': view }));
    const first = renderApp('/x/backlog');
    const project = await screen.findByRole('button', { name: /Project backlog/ });
    expect(project).toHaveAttribute('aria-expanded', 'false');
    expect(project).toHaveTextContent('(7)');
    fireEvent.click(project);
    expect(project).toHaveAttribute('aria-expanded', 'true');
    first.unmount();
    renderApp('/x/backlog');
    expect(
      await screen.findByRole('button', { name: /Project backlog/ }),
    ).toHaveAttribute('aria-expanded', 'true');
  });

  it('a project group collapsed before 1.1 still reads as folded', async () => {
    localStorage.setItem(storageKey('x', 'backlog'), JSON.stringify(['@project']));
    mockApi(projectRoutes());
    renderApp('/x/backlog');
    const project = await screen.findByRole('button', { name: /Project backlog/ });
    expect(project).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(project);
    expect(project).toHaveAttribute('aria-expanded', 'true');
    expect(localStorage.getItem(storageKey('x', 'backlog'))).toBe(
      JSON.stringify(['@project-backlog:open']),
    );
  });
});
