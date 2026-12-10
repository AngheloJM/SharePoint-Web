import { Menu, Sun, Moon, LogOut, CalendarClock } from 'lucide-react';
import { useNow } from '../../hooks/useNow';

const fmtFecha = new Intl.DateTimeFormat('es-BO', { weekday: 'long', day: 'numeric', month: 'long' });
const fmtHora = new Intl.DateTimeFormat('es-BO', { hour: '2-digit', minute: '2-digit' });

export default function TopBar({ vista, theme, onToggleTheme, onLogout, onAbrirMenu }) {
  const now = useNow();
  const Icono = vista.icon;
  return (
    <header className="topbar">
      <button className="btn-icon topbar-menu" onClick={onAbrirMenu} aria-label="Abrir menú">
        <Menu size={20} />
      </button>
      <div className="topbar-title">
        <h1><Icono size={22} className="text-primary" /> {vista.label}</h1>
        <p>{vista.desc}</p>
      </div>
      <div className="topbar-right">
        <div className="app-eyebrow topbar-fecha">
          <CalendarClock size={14} />
          <span className="capitalize-first">{fmtFecha.format(now)}</span>
          <span className="app-eyebrow-sep">·</span>
          <span className="tabular-nums">{fmtHora.format(now)}</span>
        </div>
        <button onClick={onToggleTheme} className="btn-icon" aria-label="Cambiar tema"
          title={theme === 'dark' ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'}>
          {theme === 'dark' ? <Sun size={20} className="icon-swap" /> : <Moon size={20} className="icon-swap" />}
        </button>
        <button onClick={onLogout} className="btn-icon-danger" title="Cerrar sesión" aria-label="Cerrar sesión">
          <LogOut size={20} />
        </button>
      </div>
    </header>
  );
}
