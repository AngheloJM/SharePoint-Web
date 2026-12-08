import { FileSpreadsheet, Download, RefreshCw, AlertTriangle, CheckCircle2 } from 'lucide-react';
import Modal from '../../components/ui/Modal';

const HOJAS = [
  ['Resumen', 'Procesadas, observadas, desestimadas y por otro canal, con % y duración promedio del RPA.'],
  ['Por lista y tipo', 'Lista 1 / Lista 2 × tipo de baja × B2B/B2C × estado.'],
  ['Por día', 'Gestiones de cada día del mes por estado y horas de ejecución del RPA.'],
  ['Observaciones', 'Motivos de las bajas observadas y desestimadas.'],
  ['Ingresos', 'Lo que entró en el mes (por fecha de creación) y cómo está hoy.'],
  ['Detalle gestiones', 'Una fila por gestión del mes.'],
];

export default function ReporteMensualModal({ periodo, setPeriodo, loading, error, listo, onDescargar, onClose }) {
  return (
    <Modal
      title="Reporte Mensual"
      icon={<FileSpreadsheet size={16} className="text-white" />}
      subtitle="Descarga en Excel las bajas gestionadas en un mes (Lista 1 y Lista 2)."
      onClose={onClose}
    >
      <form onSubmit={onDescargar} className="flex items-center gap-3" style={{ flexWrap: 'wrap' }}>
        <input
          type="month"
          value={periodo}
          onChange={(e) => setPeriodo(e.target.value)}
          className="modal-input"
          style={{ flex: '1 1 180px' }}
          aria-label="Mes del reporte"
          required
        />
        <button type="submit" className="btn-primary px-6 shrink-0" disabled={loading || !periodo}>
          {loading ? <RefreshCw className="animate-spin w-5 h-5" /> : <Download size={16} />}
          <span className="ml-2">{loading ? 'Generando…' : 'Descargar'}</span>
        </button>
      </form>

      {loading && (
        <div className="text-text-dim text-xs mt-4">
          Consultando SharePoint: puede tardar 1–2 minutos. No cierres esta ventana.
        </div>
      )}

      {error && (
        <div className="modal-error" role="alert">
          <AlertTriangle size={16} />
          {error}
        </div>
      )}

      {listo && !loading && (
        <div className="flex items-center gap-2 text-xs text-accent mt-4">
          <CheckCircle2 size={14} />
          Descargado: {listo}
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
          Una gestión cuenta en el mes según su fecha de fin de ejecución del RPA; si no la tiene (marcada a
          mano), según su última modificación. Horario de Bolivia.
        </div>
      </div>
    </Modal>
  );
}
