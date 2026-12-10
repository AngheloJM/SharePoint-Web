import { Calendar, RefreshCw, Search, Sun, CalendarClock, CalendarCheck, CalendarFold } from 'lucide-react';
import { ATAJOS } from '../reporte-mensual/useReporteMensual';

const ICONOS = { hoy: Sun, '7d': CalendarClock, mes: CalendarCheck, '30d': CalendarFold };
const ATAJOS_GESTIONES = ATAJOS.filter((a) => a.id in ICONOS);

/** Consulta de gestiones: estado + rango de fechas (opcional) + Consultar (siempre datos frescos). */
export default function FilterBar({
  loading, statusFilter, setStatusFilter, fromDate, setFromDate, toDate, setToDate, onSearch, elapsedTime,
}) {
  const hoy = new Date().toISOString().slice(0, 10);
  return (
    <section className="glass consulta-card animate-in relative overflow-hidden">
      {loading && (
        <div className="absolute top-0 left-0 w-full h-1 bg-white/10" role="status" aria-label="Consultando SharePoint">
          <div className="h-full bg-accent shiny-progress-bar" style={{ width: '100%' }} />
        </div>
      )}

      <form className="consulta-grid" onSubmit={(e) => { e.preventDefault(); onSearch(); }}>
        <div className="date-input-group">
          <label>Estado de gestión</label>
          <div className="segmented-control" role="group" aria-label="Estado de gestión">
            {[['pendiente', 'Pendientes'], ['procesados', 'Procesados']].map(([id, label]) => (
              <button key={id} type="button" onClick={() => setStatusFilter(id)}
                aria-pressed={statusFilter === id} className={statusFilter === id ? 'active' : ''}>
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="date-input-group">
          <label htmlFor="filter-from-date">Desde</label>
          <div className="premium-input-container">
            <Calendar size={16} />
            <input id="filter-from-date" type="date" value={fromDate} max={toDate || hoy}
              onChange={(e) => setFromDate(e.target.value)}
              onClick={(e) => e.target.showPicker && e.target.showPicker()}
              className="premium-input cursor-pointer" />
          </div>
        </div>

        <div className="date-input-group">
          <label htmlFor="filter-to-date">Hasta</label>
          <div className="premium-input-container">
            <Calendar size={16} />
            <input id="filter-to-date" type="date" value={toDate} min={fromDate} max={hoy}
              onChange={(e) => setToDate(e.target.value)}
              onClick={(e) => e.target.showPicker && e.target.showPicker()}
              className="premium-input cursor-pointer" />
          </div>
        </div>

        <button type="submit" className="btn-primary btn-search consulta-btn" disabled={loading}>
          {loading ? (
            <>
              <RefreshCw className="w-5 h-5 animate-spin" />
              <span className="font-mono text-xs">{elapsedTime.toFixed(1)} s</span>
            </>
          ) : (
            <>
              <Search className="w-5 h-5" />
              <span className="font-bold">Consultar</span>
            </>
          )}
        </button>
      </form>

      <div className="consulta-atajos">
        <span className="text-text-dark text-xs">Rango rápido:</span>
        {ATAJOS_GESTIONES.map((a) => {
          const Icono = ICONOS[a.id];
          const [d, h] = a.calcular();
          const activo = d === fromDate && h === toDate;
          return (
            <button key={a.id} type="button" className={`rp-chip${activo ? ' active' : ''}`} aria-pressed={activo}
              onClick={() => { setFromDate(d); setToDate(h); }}>
              <Icono size={14} /> {a.label}
            </button>
          );
        })}
        {(fromDate || toDate) && (
          <button type="button" className="rp-chip" onClick={() => { setFromDate(''); setToDate(''); }}>
            Sin fechas
          </button>
        )}
        <span className="text-text-dark text-xs consulta-nota">
          Sin fechas se revisan las 1.000 gestiones más recientes de cada lista.
        </span>
      </div>
    </section>
  );
}
