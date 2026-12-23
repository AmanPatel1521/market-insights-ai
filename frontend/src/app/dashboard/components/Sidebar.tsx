'use client';
import DashboardIcon from '@mui/icons-material/Dashboard';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import AnalyticsIcon from '@mui/icons-material/Analytics';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import ListIcon from '@mui/icons-material/List';
import SettingsIcon from '@mui/icons-material/Settings';
import HelpOutlineIcon from '@mui/icons-material/HelpOutline';

const NAV_ITEMS = [
  { id: 'dashboard', icon: DashboardIcon, label: 'Dashboard' },
  { id: 'markets', icon: ShowChartIcon, label: 'Markets' },
  { id: 'signals', icon: TrendingUpIcon, label: 'Signals' },
  { id: 'analytics', icon: AnalyticsIcon, label: 'Analytics' },
  { id: 'portfolio', icon: ListIcon, label: 'Portfolio' },
  { id: 'settings', icon: SettingsIcon, label: 'Settings' },
  { id: 'help', icon: HelpOutlineIcon, label: 'Help' },
];

export default function Sidebar({ active, onChange }: { active: string; onChange: (id: string) => void }) {
  return (
    <nav aria-label="Sidebar" style={{
      width: 60, overflowY: 'auto', background: '#0A0F1E', borderRight: '1px solid rgba(59,130,246,0.1)',
      display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '16px 0', gap: 4, flexShrink: 0,
    }}>
      {/* Logo */}
      <div style={{
        width: 36, height: 36, borderRadius: 10, marginBottom: 20, flexShrink: 0,
        background: 'linear-gradient(135deg,#2563EB,#0EA5E9)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: 18, color: 'white', fontWeight: 800, boxShadow: '0 0 20px rgba(37,99,235,0.4)',
      }}>M</div>

      {NAV_ITEMS.map(item => (
        <button
          key={item.id}
          title={item.label}
          aria-label={item.label}
          aria-current={active === item.id ? 'page' : undefined}
          onClick={() => onChange(item.id)}
          style={{
            width: 40, height: 40, flexShrink: 0, borderRadius: 8, border: 'none', cursor: 'pointer',
            display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 16,
            background: active === item.id ? 'rgba(37,99,235,0.2)' : 'transparent',
            color: active === item.id ? '#3B82F6' : '#475569',
            transition: 'all 150ms ease',
          }}
          onMouseEnter={e => { if (active !== item.id) (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.08)'; }}
          onMouseLeave={e => { if (active !== item.id) (e.currentTarget as HTMLElement).style.background = 'transparent'; }}
        >
          <item.icon fontSize="small" />
        </button>
      ))}
    </nav>
  );
}
