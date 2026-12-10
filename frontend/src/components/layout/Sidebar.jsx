import { LayoutDashboard, ListChecks, FileSearch, UploadCloud, FileSpreadsheet, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';

export const VISTAS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, desc: 'Actividad y pendientes en tiempo real' },
  { id: 'gestiones', label: 'Gestiones', icon: ListChecks, desc: 'Consultar pendientes o procesadas por fecha' },
  { id: 'diagnostico', label: 'Diagnóstico', icon: FileSearch, desc: 'Buscar una línea por número o ID' },
  { id: 'carga', label: 'Cargar Excel', icon: UploadCloud, desc: 'Marcar gestiones en lote desde un Excel' },
  { id: 'reportes', label: 'Reportes', icon: FileSpreadsheet, desc: 'Excel por mes o rango de fechas' },
];

/**
 * Menú lateral. En escritorio se expande o se reduce a iconos (`colapsado`);
 * en móvil es un panel deslizable que se abre con el botón de menú (`abiertoMovil`).
 */
export default function Sidebar({ ruta, onNavegar, colapsado, onToggleColapsado, abiertoMovil, onCerrarMovil }) {
  return (
    <>
      <div className={`sidebar-backdrop${abiertoMovil ? ' visible' : ''}`} onClick={onCerrarMovil} aria-hidden="true" />
      <aside className={`sidebar${colapsado ? ' colapsado' : ''}${abiertoMovil ? ' abierto' : ''}`} aria-label="Menú principal">
        <div className="sidebar-brand">
          <div className="sidebar-logo">VG</div>
          <div className="sidebar-brand-text">
            <strong>Visor de Gestiones</strong>
            <span>Bajas · SharePoint</span>
          </div>
          <button className="sidebar-close-movil" onClick={onCerrarMovil} aria-label="Cerrar menú">
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {VISTAS.map(({ id, label, icon: Icono, desc }) => (
            <button
              key={id}
              className={`sidebar-item${ruta === id ? ' activo' : ''}`}
              onClick={() => onNavegar(id)}
              aria-current={ruta === id ? 'page' : undefined}
              title={colapsado ? `${label} — ${desc}` : desc}
            >
              <Icono size={20} className="sidebar-item-icon" />
              <span className="sidebar-item-label">{label}</span>
            </button>
          ))}
        </nav>

        <button className="sidebar-toggle" onClick={onToggleColapsado}
          aria-label={colapsado ? 'Expandir menú' : 'Contraer menú'} title={colapsado ? 'Expandir menú' : 'Contraer menú'}>
          {colapsado ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          <span className="sidebar-item-label">Contraer menú</span>
        </button>
      </aside>
    </>
  );
}
