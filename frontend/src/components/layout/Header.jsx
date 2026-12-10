import { UploadCloud, FileSearch, FileSpreadsheet, Sun, Moon, LogOut, CalendarClock } from 'lucide-react';
import { useNow } from '../../hooks/useNow';

const fmtFecha = new Intl.DateTimeFormat('es-BO', { weekday: 'long', day: 'numeric', month: 'long' });
const fmtHora = new Intl.DateTimeFormat('es-BO', { hour: '2-digit', minute: '2-digit' });

const ACCIONES = [
  { key: 'diag', label: 'Diagnóstico', icon: FileSearch, title: 'Buscar una línea por número o ID y ver todos sus datos' },
  { key: 'carga', label: 'Cargar Excel', icon: UploadCloud, title: 'Cargar un Excel con líneas procesadas y marcarlas en lote' },
  { key: 'reporte', label: 'Reportes', icon: FileSpreadsheet, title: 'Descargar en Excel el reporte de bajas de un mes o rango de fechas' },
];

export default function Header({ theme, onToggleTheme, onOpenCarga, onOpenDiag, onOpenReporte, onLogout }) {
  const now = useNow();
  const handlers = { diag: onOpenDiag, carga: onOpenCarga, reporte: onOpenReporte };

  return (
    <header className="app-header animate-in">
      <div className="app-header-top">
        <div className="app-title-block">
          <div className="app-eyebrow">
            <CalendarClock size={14} />
            <span className="capitalize-first">{fmtFecha.format(now)}</span>
            <span className="app-eyebrow-sep">·</span>
            <span className="tabular-nums">{fmtHora.format(now)}</span>
          </div>
          <h1 className="app-title title-gradient">Visor de Gestiones</h1>
          <p className="app-subtitle">Bajas y migraciones de SharePoint · Lista 1 y Lista 2</p>
        </div>

        <div className="app-header-icons">
          <button onClick={onToggleTheme} className="btn-icon" aria-label="Cambiar tema"
            title={theme === 'dark' ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'}>
            {theme === 'dark' ? <Sun size={20} className="icon-swap" /> : <Moon size={20} className="icon-swap" />}
          </button>
          <button onClick={onLogout} className="btn-icon-danger" title="Cerrar sesión" aria-label="Cerrar sesión">
            <LogOut size={20} />
          </button>
        </div>
      </div>

      <nav className="app-actions" aria-label="Acciones">
        {ACCIONES.map(({ key, label, icon: Icono, title }, i) => (
          <button key={key} onClick={handlers[key]} className="action-tile animate-in"
            style={{ animationDelay: `${0.05 + i * 0.06}s` }} title={title}>
            <span className="action-tile-icon"><Icono size={18} /></span>
            <span className="action-tile-label">{label}</span>
          </button>
        ))}
      </nav>
    </header>
  );
}
