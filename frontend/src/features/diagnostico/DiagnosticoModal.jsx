import {
  FileSearch, RefreshCw, Search, AlertTriangle, CheckCircle2, Smartphone, Hash, MessageSquareWarning,
  ChevronDown, Database,
} from 'lucide-react';
import Modal from '../../components/ui/Modal';

const MODOS = [
  { id: 'linea', label: 'Número de línea', icon: Smartphone, placeholder: 'Ej: 70000000', hint: 'Busca todas las gestiones de esa línea en Lista 1 y Lista 2.' },
  { id: 'id', label: 'ID SharePoint', icon: Hash, placeholder: 'Ej: 133274', hint: 'Busca ese ID en Lista 1 y Lista 2 (cada lista tiene sus propios IDs).' },
];

/** Color del estado de la baja (Baja Realizada). */
function colorBaja(estado) {
  if (!estado) return 'var(--text-dark)';
  if (estado.includes('Procesada')) return 'var(--success)';
  if (estado.includes('Observada')) return 'var(--warning)';
  if (estado.includes('Desestimada')) return 'var(--danger)';
  return 'var(--secondary)';
}

/** Color del diagnóstico del flujo (solo Lista 1). */
function colorFlujo(estado) {
  if (estado === 'Pendiente') return 'var(--danger)';
  if (estado === 'Procesado') return 'var(--success)';
  if (estado === 'Mal cargada') return 'var(--warning)';
  return 'var(--text-dark)';
}

/** '2026-11-04T15:20:00' (hora Bolivia) → '04/11/2026 15:20' */
function fecha(iso) {
  if (!iso) return null;
  const [d, t = ''] = iso.split('T');
  return `${d.split('-').reverse().join('/')} ${t.slice(0, 5)}`.trim();
}

function Badge({ color, children }) {
  return (
    <span className="dg-badge" style={{ color, background: `color-mix(in srgb, ${color} 14%, transparent)`, borderColor: `color-mix(in srgb, ${color} 35%, transparent)` }}>
      {children}
    </span>
  );
}

function Dato({ label, value }) {
  return (
    <div className="dg-dato">
      <div className="dg-dato-label">{label}</div>
      <div className={`dg-dato-value${value ? '' : ' vacio'}`}>{value || '—'}</div>
    </div>
  );
}

function Resultado({ r }) {
  const baja = r.baja_realizada;
  const duracion = r.duracion_rpa_min != null ? `${r.duracion_rpa_min} min` : null;
  return (
    <div className="glass dg-card">
      <div className="dg-head">
        <div className="dg-lista">
          <span className={`dg-lista-num ${r.lista === 'gestion_baja' ? 'l1' : 'l2'}`}>
            <Database size={12} /> {r.lista_numero}
          </span>
          <span className="dg-lista-nombre">{r.lista_nombre}</span>
        </div>
        <Badge color={colorBaja(baja)}>{baja || 'Sin estado (vacío)'}</Badge>
      </div>

      <div className="dg-ids">
        <span>ID <strong>{r.id}</strong></span>
        <span>Línea <strong className="font-mono">{r.phone_number || 'N/A'}</strong></span>
        {r.otrs && <span>OTRS <strong>{r.otrs}</strong></span>}
      </div>

      <div className={`dg-obs${r.observaciones ? '' : ' vacio'}`}>
        <MessageSquareWarning size={16} />
        <div>
          <div className="dg-dato-label">Observación</div>
          <div>{r.observaciones || 'Sin observación'}</div>
        </div>
      </div>

      <div className="dg-grid">
        <Dato label="Tipo de baja" value={r.tipo_baja !== 'N/A' ? r.tipo_baja : null} />
        <Dato label="Negocio" value={r.negocio} />
        <Dato label="Deuda pendiente" value={r.deuda_pendiente} />
        {r.lista === 'gestion_baja' && <Dato label="Servicio" value={r.servicio} />}
        {r.lista === 'gestion_baja' && <Dato label="Tipo de gestión" value={r.tipo_gestion} />}
        <Dato label="Creado" value={fecha(r.created)} />
        <Dato label="Última modificación" value={fecha(r.modified)} />
        <Dato label="Inicio ejecución RPA" value={fecha(r.inicio_rpa)} />
        <Dato label="Fin ejecución RPA" value={fecha(r.fin_rpa)} />
        <Dato label="Observación RPA" value={fecha(r.observacion_rpa)} />
        <Dato label="Duración RPA" value={duracion} />
      </div>

      {r.estado && (
        <div className="dg-flujo">
          <div className="flex items-center gap-2 mb-2" style={{ flexWrap: 'wrap' }}>
            <span className="dg-dato-label" style={{ margin: 0 }}>Flujo hacia el RPA:</span>
            <Badge color={colorFlujo(r.estado)}>{r.estado}</Badge>
          </div>
          {r.faltantes?.length > 0 ? (
            <div className="space-y-2">
              {r.faltantes.map((f) => (
                <div key={f.campo} className="flex items-start gap-3 text-xs">
                  <AlertTriangle size={14} style={{ color: 'var(--warning)', flexShrink: 0, marginTop: '2px' }} />
                  <div>
                    <span className="text-text-main font-semibold">{f.display}</span>
                    <span className="text-text-dim"> — esperado: </span>
                    <span className="text-accent">"{f.esperado}"</span>
                    <span className="text-text-dim"> · actual: </span>
                    <span className="text-danger">{f.actual}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            r.estado !== 'Otro' && (
              <div className="flex items-center gap-2 text-xs text-accent">
                <CheckCircle2 size={14} />
                Todos los campos del flujo están correctos.
              </div>
            )
          )}
        </div>
      )}

      {r.campos?.length > 0 && (
        <details className="dg-todos">
          <summary>
            <ChevronDown size={14} className="dg-chevron" />
            Ver todos los campos ({r.campos.length})
          </summary>
          <div className="dg-tabla">
            {r.campos.map((c) => (
              <div key={c.campo} className="dg-fila" title={c.campo}>
                <div className="dg-fila-label">{c.etiqueta}</div>
                <div className="dg-fila-valor">{c.valor}</div>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

export default function DiagnosticoModal({
  query, setQuery, modo, setModo, results, loading, error, searched, onSearch, onClose,
}) {
  const actual = MODOS.find((m) => m.id === modo) || MODOS[0];
  const n1 = results.filter((r) => r.lista === 'gestion_baja').length;
  const n2 = results.length - n1;

  return (
    <Modal
      title="Diagnóstico de Línea"
      icon={<FileSearch size={16} className="text-white" />}
      subtitle="Consulta el estado, la observación y todos los datos de una línea en Lista 1 y Lista 2."
      onClose={onClose}
    >
      <div className="rp-tabs" role="tablist" aria-label="Buscar por">
        {MODOS.map((m) => {
          const Icono = m.icon;
          return (
            <button key={m.id} type="button" role="tab" aria-selected={modo === m.id}
              className={modo === m.id ? 'active' : ''} onClick={() => setModo(m.id)}>
              <Icono size={16} /> {m.label}
            </button>
          );
        })}
      </div>

      <form onSubmit={onSearch} className="flex items-center gap-3 mt-4" style={{ flexWrap: 'wrap' }}>
        <input
          type="text"
          inputMode="numeric"
          autoFocus
          placeholder={actual.placeholder}
          value={query}
          onChange={(e) => setQuery(e.target.value.replace(/\D/g, ''))}
          className="modal-input"
          style={{ flex: '1 1 180px' }}
          aria-label={actual.label}
        />
        <button type="submit" className="btn-primary px-6 shrink-0" disabled={loading || !query}>
          {loading ? <RefreshCw className="animate-spin w-5 h-5" /> : <Search size={16} />}
          <span className="ml-2">Buscar</span>
        </button>
      </form>
      <div className="text-[11px] text-text-dark mt-2">{actual.hint}</div>

      {error && (
        <div className="modal-error" role="alert">
          <AlertTriangle size={16} />
          {error}
        </div>
      )}

      <div className="mt-6 space-y-6">
        {searched && !loading && results.length === 0 && !error && (
          <div className="text-center text-text-dim text-sm py-8">
            No se encontró ninguna gestión con ese {modo === 'id' ? 'ID' : 'número de línea'}.
          </div>
        )}

        {results.length > 0 && (
          <div className="text-xs text-text-dim">
            {results.length} gestión{results.length === 1 ? '' : 'es'} encontrada{results.length === 1 ? '' : 's'}
            {' · '}Lista 1: {n1} · Lista 2: {n2} · la más reciente primero
          </div>
        )}

        {results.map((r) => <Resultado key={`${r.lista}-${r.id}`} r={r} />)}
      </div>
    </Modal>
  );
}
