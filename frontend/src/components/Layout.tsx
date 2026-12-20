import React from 'react';
import {
  LayoutDashboard,
  Briefcase,
  ShieldCheck,
  UserCheck,
  Globe,
  Settings,
  Rocket,
} from 'lucide-react';

export type NavPage = 'overview' | 'pipeline' | 'approvals' | 'profile' | 'sources' | 'settings';

interface LayoutProps {
  active: NavPage;
  onNavigate: (page: NavPage) => void;
  awaitingCount: number;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ id: NavPage; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'pipeline', label: 'Job Pipeline', icon: Briefcase },
  { id: 'approvals', label: 'Approval Queue', icon: ShieldCheck },
  { id: 'profile', label: 'Master Profile', icon: UserCheck },
  { id: 'sources', label: 'Sources & Boards', icon: Globe },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC<LayoutProps> = ({ active, onNavigate, awaitingCount, children }) => {
  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Rocket className="h-4 w-4" />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-900">JobPilot AI</div>
            <div className="text-[11px] text-slate-500">2027 Fresher Agent</div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const isActive = active === id;
            return (
              <button
                key={id}
                onClick={() => onNavigate(id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? 'bg-indigo-50 text-indigo-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className={`h-4 w-4 ${isActive ? 'text-indigo-600' : 'text-slate-400'}`} />
                  {label}
                </span>
                {id === 'approvals' && awaitingCount > 0 && (
                  <span className="rounded-full bg-amber-500 px-2 py-0.5 text-[11px] font-bold text-white">
                    {awaitingCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
        <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500">
          Chennai • Bengaluru • Coimbatore
          <div className="mt-1 text-slate-400">Local & human-approved only</div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        {/* Mobile nav */}
        <header className="flex items-center gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 md:hidden">
          {NAV_ITEMS.map(({ id, label }) => (
            <button
              key={id}
              onClick={() => onNavigate(id)}
              className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium ${
                active === id ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700'
              }`}
            >
              {label}
              {id === 'approvals' && awaitingCount > 0 ? ` (${awaitingCount})` : ''}
            </button>
          ))}
        </header>
        <main className="flex-1 p-5 md:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
