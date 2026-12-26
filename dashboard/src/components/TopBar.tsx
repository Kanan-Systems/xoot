// The top bar: project switcher and rename, view tabs, the goal
// menu on the tabs it narrows, legend and the live indicator.
import { NavLink, useLocation, useNavigate } from 'react-router-dom';

import { useProjects } from '../api/queries.ts';
import { GoalMenu } from './GoalMenu.tsx';
import { LastUpdated } from './LastUpdated.tsx';
import { Legend } from './Legend.tsx';
import { ProjectRename } from './ProjectRename.tsx';

const TABS = [
  { path: 'tree', label: 'Tree' },
  { path: 'lanes', label: 'Lanes' },
  { path: 'timeline', label: 'Timeline' },
  { path: 'backlog', label: 'Backlog' },
  { path: 'decisions', label: 'Decisions' },
  { path: 'board', label: 'Board' },
] as const;

// The tabs the goal menu narrows.
const GOAL_TABS: ReadonlySet<string | undefined> = new Set(['tree', 'timeline']);

interface TopBarProps {
  prefix: string;
  checkedAt: number;
  failing: boolean;
}

export function TopBar({ prefix, checkedAt, failing }: TopBarProps) {
  const tab = useLocation().pathname.split('/')[2];
  return (
    <header className="topbar">
      <h1>xoot</h1>
      <ProjectSwitcher prefix={prefix} />
      <ProjectRename prefix={prefix} />
      <nav aria-label="Views" className="tabs">
        {TABS.map((tab) => (
          <NavLink
            key={tab.path}
            to={`/${prefix}/${tab.path}`}
            className={({ isActive }) => (isActive ? 'tab tab-active' : 'tab')}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      {GOAL_TABS.has(tab) && <GoalMenu key={prefix} prefix={prefix} />}
      <Legend />
      <LastUpdated checkedAt={checkedAt} failing={failing} />
    </header>
  );
}

function ProjectSwitcher({ prefix }: { prefix: string }) {
  const projects = useProjects();
  const navigate = useNavigate();
  const listed = projects.data?.projects ?? [
    { key_prefix: prefix, name: prefix, aliases: [] },
  ];
  return (
    <label className="control">
      Project{' '}
      <select
        value={prefix}
        onChange={(event) => {
          void navigate(`/${event.target.value}/tree`);
        }}
      >
        {listed.map((project) => (
          <option key={project.key_prefix} value={project.key_prefix}>
            {project.name} ({project.key_prefix})
          </option>
        ))}
      </select>
    </label>
  );
}
