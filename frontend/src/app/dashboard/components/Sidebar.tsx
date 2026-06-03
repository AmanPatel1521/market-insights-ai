'use client';

const NAV_ITEMS = [
  { id: 'dashboard', icon: '▦', label: 'Dashboard' },
  { id: 'markets', icon: '📊', label: 'Markets' },
  { id: 'signals', icon: '📈', label: 'Signals' },
  { id: 'analytics', icon: '🕐', label: 'Analytics' },
  { id: 'portfolio', icon: '≡', label: 'Portfolio' },
  { id: 'settings', icon: '⚙', label: 'Settings' },
];

export default function Sidebar({ active, onChange }: { active: string; onChange: (id: string) => void }) {
  return (
    <div style={{
      width: 60, background: '#0A0F1E', borderRight: '1px solid rgba(59,130,246,0.1)',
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
          onClick={() => onChange(item.id)}
          style={{
            width: 40, height: 40, borderRadius: 10, border: 'none', cursor: 'pointer',
            display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 16,
            background: active === item.id ? 'rgba(37,99,235,0.2)' : 'transparent',
            color: active === item.id ? '#3B82F6' : '#475569',
            transition: 'all 150ms ease',
          }}
          onMouseEnter={e => { if (active !== item.id) (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.08)'; }}
          onMouseLeave={e => { if (active !== item.id) (e.currentTarget as HTMLElement).style.background = 'transparent'; }}
        >
          {item.icon}
        </button>
      ))}
    </div>
  );
}
