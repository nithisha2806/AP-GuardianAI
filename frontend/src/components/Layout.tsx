import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Brain,
  Building2,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  CreditCard,
  FileSearch,
  FileText,
  GitBranch,
  LayoutDashboard,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  PhoneCall,
  Scale,
  Search,
  Server,
  Settings,
  ShieldAlert,
  Sparkles,
  Sun,
  Terminal,
} from 'lucide-react';
import { api } from '../api/client';
import { useDemoPresenter } from '../context/DemoPresenterContext';
import { CommandPalette } from './CommandPalette';

const NAV_GROUPS = [
  {
    id: 'core',
    label: 'Command Center',
    items: [
      { to: '/', label: 'Executive Dashboard', icon: LayoutDashboard },
      { to: '/demo', label: 'Judge Demo & Forensics', icon: Sparkles },
      { to: '/investigate', label: 'Split-Screen Workspace', icon: FileSearch },
      { to: '/approvals', label: 'Human Approval Centre', icon: CheckSquare },
    ],
  },
  {
    id: 'intelligence',
    label: 'AI, Memory & Graph',
    items: [
      { to: '/documents', label: 'Document Intelligence', icon: FileText },
      { to: '/memory', label: 'Hindsight Memory', icon: Brain },
      { to: '/graph', label: 'Financial Graph (Neo4j)', icon: GitBranch },
      { to: '/fraud', label: 'Fraud & BEC Centre', icon: ShieldAlert },
    ],
  },
  {
    id: 'telemetry',
    label: 'Agents & Audit',
    items: [
      { to: '/timeline', label: 'Multi-Agent Timeline', icon: Activity },
      { to: '/mcp', label: 'MCP Tool Activity', icon: Terminal },
      { to: '/exceptions', label: 'Exception Queue', icon: AlertOctagon },
      { to: '/forensics', label: 'Forensic Dossiers', icon: Server },
    ],
  },
  {
    id: 'erp',
    label: 'ERP, Comms & Governance',
    items: [
      { to: '/vendors', label: 'Vendor Intelligence', icon: Building2 },
      { to: '/contracts', label: 'Contract Intelligence', icon: Scale },
      { to: '/voice', label: 'Voice Verification', icon: PhoneCall },
      { to: '/payments', label: 'Payment Journey', icon: CreditCard },
      { to: '/analytics', label: 'Analytics & Eval', icon: BarChart3 },
      { to: '/policies', label: 'Policy & Drift', icon: ShieldAlert },
      { to: '/settings', label: 'Settings & Health', icon: Settings },
    ],
  },
];

export const Layout: React.FC = () => {
  const [dark, setDark] = useState(true);
  const [collapsed, setCollapsed] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const presenter = useDemoPresenter();
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    core: true,
    intelligence: true,
    telemetry: true,
    erp: false,
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  useEffect(() => {
    const refresh = () => {
      api.getApprovals().then((list) => {
        setPendingCount(list.filter((a: any) => a.status === 'PENDING').length);
      }).catch(() => {});
    };
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <div className="h-screen overflow-hidden flex">
      {/* Collapsible Sidebar */}
      <aside
        className={`${
          collapsed ? 'w-16' : 'w-64'
        } shrink-0 border-r border-slate-200 dark:border-slate-800 card-surface flex flex-col transition-all duration-200`}
      >
        <div className="h-14 px-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <Link to="/" className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center text-white font-bold text-xs shadow shrink-0">
              AG
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="font-bold text-xs tracking-tight truncate">AP Guardian AI 2.0</div>
                <div className="text-[10px] text-muted truncate">Hindsight • LangGraph • MCP</div>
              </div>
            )}
          </Link>
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-3">
          {NAV_GROUPS.map((grp) => {
            const isOpen = collapsed || openGroups[grp.id];
            return (
              <div key={grp.id}>
                {!collapsed && (
                  <button
                    type="button"
                    onClick={() => setOpenGroups((s) => ({ ...s, [grp.id]: !s[grp.id] }))}
                    className="w-full flex items-center justify-between px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-muted hover:text-blue-500"
                  >
                    <span>{grp.label}</span>
                    {isOpen ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                  </button>
                )}

                {isOpen && (
                  <div className="space-y-0.5 mt-1">
                    {grp.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          end={item.to === '/'}
                          title={collapsed ? item.label : undefined}
                          className={({ isActive }) =>
                            `flex items-center ${collapsed ? 'justify-center' : 'justify-between'} px-2.5 py-1.5 rounded-lg text-xs font-medium transition ${
                              isActive
                                ? 'bg-blue-600 text-white shadow-sm'
                                : 'hover:bg-slate-100 dark:hover:bg-slate-800/70'
                            }`
                          }
                        >
                          <span className="flex items-center gap-2.5 min-w-0">
                            <Icon className="w-4 h-4 shrink-0" />
                            {!collapsed && <span className="truncate">{item.label}</span>}
                          </span>
                          {!collapsed && item.to === '/approvals' && pendingCount > 0 && (
                            <span className="px-1.5 py-0.5 text-[10px] rounded-full bg-amber-500 text-slate-950 font-bold">
                              {pendingCount}
                            </span>
                          )}
                        </NavLink>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </aside>

      {/* Main Column: Header + Scrollable Content + NON-OVERLAPPING Docked Subtitle Bar */}
      <div className="flex-1 min-w-0 flex flex-col h-screen">
        <header className="h-14 shrink-0 border-b border-slate-200 dark:border-slate-800 card-surface px-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setCollapsed((c) => !c)}
              className="p-1.5 rounded-lg muted-surface hover:opacity-80"
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
            </button>

            <button
              onClick={() => setCmdOpen(true)}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg muted-surface text-xs text-muted hover:text-blue-500 w-56 sm:w-72 justify-between"
            >
              <span className="inline-flex items-center gap-2">
                <Search className="w-3.5 h-3.5" /> Quick jump / search...
              </span>
              <kbd className="px-1.5 py-0.5 text-[10px] font-mono rounded bg-slate-200 dark:bg-slate-800">Ctrl+K</kbd>
            </button>
          </div>

          <div className="flex items-center gap-2.5 text-xs">
            <Link
              to="/approvals"
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-semibold ${
                pendingCount > 0 ? 'bg-amber-500/20 text-amber-500 border border-amber-500/40' : 'muted-surface text-muted'
              }`}
            >
              <CheckSquare className="w-3.5 h-3.5" />
              {pendingCount > 0 ? `${pendingCount} HITL Pending` : 'HITL Clear'}
            </Link>

            <Link to="/settings" className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg muted-surface text-[11px] font-mono text-emerald-500">
              <span className="w-2 h-2 rounded-full bg-emerald-500" /> MCP + LangGraph Ready
            </Link>

            <button
              onClick={() => setDark((d) => !d)}
              className="p-2 rounded-lg muted-surface hover:opacity-80"
              title="Toggle light/dark theme"
            >
              {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-blue-600" />}
            </button>
          </div>
        </header>

        <main className="flex-1 min-h-0 overflow-y-auto">
          <div className="max-w-[1600px] mx-auto p-6">
            <Outlet />
          </div>
        </main>

        {/* Dedicated Non-Overlapping Subtitle & Guided Video Presenter Dock */}
        {presenter.active && (
          <footer className="shrink-0 border-t-2 border-blue-500/60 bg-slate-950 text-white px-5 py-3 shadow-2xl">
            <div className="max-w-[1560px] mx-auto space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  {presenter.recording && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-600 font-bold text-[10px] animate-pulse">
                      REC
                    </span>
                  )}
                  <span className="px-2 py-0.5 rounded bg-blue-600 font-bold text-[10px]">
                    CC {presenter.stepIdx + 1}/{presenter.steps.length}
                  </span>
                  <span className="font-semibold text-blue-300">{presenter.steps[presenter.stepIdx]?.chapter}</span>
                  <span className="font-mono text-[11px] text-slate-400">
                    {String(Math.floor(presenter.elapsedTotalSec / 60)).padStart(2, '0')}:
                    {String(presenter.elapsedTotalSec % 60).padStart(2, '0')} elapsed •{' '}
                    {presenter.secondsLeft > 0 ? `${presenter.secondsLeft}s left` : 'finishing narration...'}
                  </span>
                  <span className="inline-flex items-end gap-0.5 h-3 ml-1" aria-hidden="true">
                    {[0, 1, 2].map((bar) => (
                      <span
                        key={bar}
                        className="w-1 rounded-full bg-blue-400 transition-all duration-150"
                        style={{ height: `${((presenter.pulseTick + bar) % 3 + 1) * 4}px` }}
                      />
                    ))}
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => presenter.goToStep(presenter.stepIdx - 1)}
                    disabled={presenter.stepIdx === 0}
                    className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 disabled:opacity-40"
                  >
                    Prev
                  </button>
                  <button
                    onClick={presenter.togglePause}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 font-semibold"
                  >
                    {presenter.paused ? 'Resume' : 'Pause'}
                  </button>
                  <button
                    onClick={() => presenter.goToStep(presenter.stepIdx + 1)}
                    disabled={presenter.stepIdx === presenter.steps.length - 1}
                    className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 disabled:opacity-40"
                  >
                    Next
                  </button>
                  <button
                    onClick={presenter.stopTour}
                    className="px-2.5 py-1 rounded bg-rose-600 hover:bg-rose-700 font-semibold"
                  >
                    Stop
                  </button>
                </div>
              </div>
              <p className="text-sm font-medium leading-snug text-slate-100">
                {presenter.steps[presenter.stepIdx]?.subtitle}
              </p>
            </div>
          </footer>
        )}
      </div>

      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />
    </div>
  );
};
