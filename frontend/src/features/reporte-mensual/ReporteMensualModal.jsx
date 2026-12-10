import {
  FileSpreadsheet, Download, RefreshCw, AlertTriangle, CheckCircle2, CalendarDays, CalendarRange,
  ChevronLeft, ChevronRight, Sun, History, CalendarCheck, CalendarClock, CalendarFold,
} from 'lucide-react';
import Modal from '../../components/ui/Modal';
import { ATAJOS, MESES, diasEntre, formatear, iso } from './useReporteMensual';

const HOJAS = [
  ['Resumen', 'Procesadas, observadas, desestimadas y por otro canal, con % y duración promedio del RPA.'],
  ['Por lista y tipo', 'Lista 1 / Lista 2 × tipo de baja × B2B/B2C × estado.'],
  ['Por día', 'Gestiones de cada día del período por estado y horas de ejecución del RPA.'],
  ['Observaciones', 'Motivos de las bajas observadas y desestimadas.'],
  ['Ingresos', 'Lo que entró en el período (por fecha de creación) y cómo está hoy.'],
  ['Detalle gestiones', 'Una fila por gestión del período.'],
];

const ICONOS_ATAJO = {
  hoy: Sun,
  ayer: History,
  semana: CalendarDays,
  '7d': CalendarClock,
  mes: CalendarCheck,
  '30d': CalendarFold,
};

const ANIO_MIN = 2020;

function SelectorMes({ anio, setAnio, mes, setMes }) {
  const hoy = new Date();
  const anioActual = hoy.getFullYear();
  const mesActual = hoy.getMonth() + 1;
  return (
    <div>
      <div className="rp-year">
        <button type="button" className="rp-icon-btn" onClick={() => setAnio(anio - 1)}
          disabled={anio <= ANIO_MIN} aria-label="Año anterior">
          <ChevronLeft size={18} />
        </button>
        <span className="rp-year-label">{anio}</span>
        <button type="button" className="rp-icon-btn" onClick={() => setAnio(anio + 1)}
          disabled={anio >= anioActual} aria-label="Año siguiente">
          <ChevronRight size={18} />
        </button>
      </div>
      <div className="rp-month-grid" role="radiogroup" aria-label="Mes del reporte">
        {MESES.map((nombre, i) => {
          const m = i + 1;
          const futuro = anio > anioActual || (anio === anioActual && m > mesActual);
          const activo = m === mes;
          return (
            <button
              key={nombre}
              type="button"
              role="radio"
              aria-checked={activo}
              disabled={futuro}
              className={`rp-chip${activo ? ' active' : ''}`}
              onClick={() => setMes(m)}
              title={futuro ? 'Mes futuro' : `${nombre} ${anio}`}
            >
              <CalendarDays size={14} />
              <span>{nombre.slice(0, 3)}</span>
              {anio === anioActual && m === mesActual && <span className="rp-dot" aria-label="(en curso)" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function SelectorRango({ desde, setDesde, hasta, setHasta, aplicarAtajo }) {
  const hoy = iso(new Date());
  return (
    <div>
      <div className="rp-presets">
        {ATAJOS.map((a) => {
          const Icono = ICONOS_ATAJO[a.id];
          const [d, h] = a.calcular();
          const activo = d === desde && h === hasta;
          return (
            <button key={a.id} type="button" className={`rp-chip${activo ? ' active' : ''}`}
              onClick={() => aplicarAtajo(a)} aria-pressed={activo}>
              <Icono size={14} />
              <span>{a.label}</span>
            </button>
          );
        })}
      </div>
      <div className="rp-dates">
        <label className="rp-date">
          <span>Desde</span>
          <input type="date" className="modal-input" value={desde} max={hasta || hoy}
            onChange={(e) => setDesde(e.target.value)} required />
        </label>
        <label className="rp-date">
          <span>Hasta</span>
          <input type="date" className="modal-input" value={hasta} min={desde} max={hoy}
            onChange={(e) => setHasta(e.target.value)} required />
        </label>
      </div>
    </div>
  );
}

export default function ReporteMensualModal({ r }) {
  const dias = diasEntre(r.desde, r.hasta);
  const resumen = r.modo === 'mes'
    ? `${MESES[r.mes - 1]} ${r.anio}`
    : `${formatear(r.desde)} al ${formatear(r.hasta)} · ${dias} día${dias === 1 ? '' : 's'}`;

  return (
    <Modal
      title="Reporte de Bajas"
      icon={<FileSpreadsheet size={16} className="text-white" />}
      subtitle="Descarga en Excel las bajas gestionadas en un mes o rango de fechas (Lista 1 y Lista 2)."
      onClose={r.closeReporte}
      inline
    >
      <form onSubmit={r.descargarReporte}>
        <div className="rp-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={r.modo === 'mes'}
            className={r.modo === 'mes' ? 'active' : ''} onClick={() => r.setModo('mes')}>
            <CalendarDays size={16} /> Por mes
          </button>
          <button type="button" role="tab" aria-selected={r.modo === 'rango'}
            className={r.modo === 'rango' ? 'active' : ''} onClick={() => r.setModo('rango')}>
            <CalendarRange size={16} /> Rango de fechas
          </button>
        </div>

        <div className="mt-4">
          {r.modo === 'mes' ? (
            <SelectorMes anio={r.anio} setAnio={r.setAnio} mes={r.mes} setMes={r.setMes} />
          ) : (
            <SelectorRango desde={r.desde} setDesde={r.setDesde} hasta={r.hasta} setHasta={r.setHasta}
              aplicarAtajo={r.aplicarAtajo} />
          )}
        </div>

        <div className="rp-footer">
          <div className="rp-summary">
            <span className="text-text-dark">Período:</span>{' '}
            <strong className="text-text-main">{r.errorRango ? '—' : resumen}</strong>
          </div>
          <button type="submit" className="btn-primary px-6 shrink-0" disabled={r.reporteLoading || !!r.errorRango}>
            {r.reporteLoading ? <RefreshCw className="animate-spin w-5 h-5" /> : <Download size={16} />}
            <span className="ml-2">{r.reporteLoading ? 'Generando…' : 'Descargar'}</span>
          </button>
        </div>
      </form>

      {r.errorRango && (
        <div className="modal-error" role="alert">
          <AlertTriangle size={16} />
          {r.errorRango}
        </div>
      )}

      {r.reporteLoading && (
        <div className="text-text-dim text-xs mt-4">
          Consultando SharePoint: puede tardar 1–2 minutos. No cierres esta ventana.
        </div>
      )}

      {r.reporteError && (
        <div className="modal-error" role="alert">
          <AlertTriangle size={16} />
          {r.reporteError}
        </div>
      )}

      {r.reporteListo && !r.reporteLoading && (
        <div className="flex items-center gap-2 text-xs text-accent mt-4">
          <CheckCircle2 size={14} />
          Descargado: {r.reporteListo}
        </div>
      )}

      <div className="glass p-5 mt-6">
        <div className="text-[10px] uppercase font-bold text-text-dark tracking-wider mb-3">Contenido del Excel</div>
        <div className="space-y-2">
          {HOJAS.map(([hoja, desc]) => (
            <div key={hoja} className="text-xs">
              <span className="text-text-main font-semibold">{hoja}</span>
              <span className="text-text-dim"> — {desc}</span>
            </div>
          ))}
        </div>
        <div className="text-[11px] text-text-dark mt-4">
          Una gestión cuenta en el período según su fecha de fin de ejecución del RPA; si no la tiene (marcada
          a mano), según su última modificación. Horario de Bolivia.
        </div>
      </div>
    </Modal>
  );
}
