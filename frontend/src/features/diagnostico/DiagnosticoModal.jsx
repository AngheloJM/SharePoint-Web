import { Fragment, useState } from 'react';
import {
  FileSearch, RefreshCw, Search, AlertTriangle, CheckCircle2, Smartphone, Hash, MessageSquareWarning,
  ChevronDown, ChevronRight, Database, Pencil,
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
  if (estado === 'Mal cargada') return 'var(--warning)';
  return 'var(--text-dark)';
}

/** 'Procesado' en el flujo solo significa que Baja Realizada ya tiene valor (salió de la cola
 * del RPA), no que la baja se haya procesado: se muestra así para no confundir. */
const textoFlujo = (estado, corto = false) => {
  if (estado !== 'Procesado') return estado;
  return corto ? 'Fuera de cola' : 'Fuera de cola (ya gestionada)';
};
// Solo en estos estados el flujo revisa los campos (y el mensaje "correctos" tiene sentido).
const REVISA_CAMPOS = ['Pendiente', 'Mal cargada'];

/** '2026-11-04T15:20:00' (hora Bolivia) → '04/11/2026 15:20' */
function fecha(iso) {
  if (!iso) return null;
  const [d, t = ''] = iso.split('T');
  return `${d.split('-').reverse().join('/')} ${t.slice(0, 5)}`.trim();
}

const duracion = (r) => (r.duracion_rpa_min != null ? `${r.duracion_rpa_min} min` : null);
const clave = (r) => `${r.lista}-${r.id}`;

function Badge({ color, children }) {
  return (
    <span className="dg-badge" style={{ color, background: `color-mix(in srgb, ${color} 14%, transparent)`, borderColor: `color-mix(in srgb, ${color} 35%, transparent)` }}>
      {children}
    </span>
  );
}

function ListaTag({ r, conNombre = true }) {
  return (
    <span className="dg-lista">
      <span className={`dg-lista-num ${r.lista === 'gestion_baja' ? 'l1' : 'l2'}`}>
        <Database size={12} /> {r.lista_numero}
      </span>
      {conNombre && <span className="dg-lista-nombre">{r.lista_nombre}</span>}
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

function Observacion({ r, onEditar }) {
  const texto = r.observaciones;
  const esL2 = r.lista === 'migracion_post_pre';
  return (
    <div className={`dg-obs${texto ? '' : ' vacio'}`}>
      <MessageSquareWarning size={16} />
      <div className="dg-obs-texto">
        <div className="dg-dato-label">Observación</div>
        <div>{texto || 'Sin observación'}</div>
      </div>
      {onEditar && (
        <button type="button" className="dg-obs-editar" onClick={(e) => { e.stopPropagation(); onEditar(r); }}
          title={esL2 ? 'Editar la observación de esta gestión (Lista 2)' : 'Editar esta gestión (Lista 1)'}
          aria-label={`Editar gestión ${r.id}`}>
          <Pencil size={14} /> Editar
        </button>
      )}
    </div>
  );
}

/** Diagnóstico del flujo hacia el RPA (solo Lista 1). */
function Flujo({ r }) {
  if (!r.estado) return null;
  return (
    <div className="dg-flujo">
      <div className="flex items-center gap-2 mb-2" style={{ flexWrap: 'wrap' }}>
        <span className="dg-dato-label" style={{ margin: 0 }}>Flujo hacia el RPA:</span>
        <Badge color={colorFlujo(r.estado)}>{textoFlujo(r.estado)}</Badge>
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
        REVISA_CAMPOS.includes(r.estado) && (
          <div className="flex items-center gap-2 text-xs text-accent">
            <CheckCircle2 size={14} />
            Todos los campos del flujo están correctos.
          </div>
        )
      )}
    </div>
  );
}

function CamposClave({ r }) {
  return (
    <>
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
      <Dato label="Duración RPA" value={duracion(r)} />
    </>
  );
}

function TodosLosCampos({ campos, columnas }) {
  return (
    <div className={`dg-tabla${columnas ? ' dg-tabla--cols' : ''}`}>
      {campos.map((c) => (
        <div key={c.campo} className="dg-fila" title={c.campo}>
          <div className="dg-fila-label">{c.etiqueta}</div>
          <div className="dg-fila-valor">{c.valor}</div>
        </div>
      ))}
    </div>
  );
}

/* ---------- Vista móvil / pantallas angostas: una tarjeta por gestión ---------- */
function Tarjeta({ r, onEditar }) {
  return (
    <div className="glass dg-card">
      <div className="dg-head">
        <ListaTag r={r} />
        <Badge color={colorBaja(r.baja_realizada)}>{r.baja_realizada || 'Sin estado (vacío)'}</Badge>
      </div>
      <div className="dg-ids">
        <span>ID <strong>{r.id}</strong></span>
        <span>Línea <strong className="font-mono">{r.phone_number || 'N/A'}</strong></span>
        {r.otrs && <span>OTRS <strong>{r.otrs}</strong></span>}
      </div>
      <Observacion r={r} onEditar={onEditar} />
      <div className="dg-grid"><CamposClave r={r} /></div>
      <Flujo r={r} />
      {r.campos?.length > 0 && (
        <details className="dg-todos">
          <summary>
            <ChevronDown size={14} className="dg-chevron" />
            Ver todos los campos ({r.campos.length})
          </summary>
          <TodosLosCampos campos={r.campos} />
        </details>
      )}
    </div>
  );
}

/* ---------- Vista de escritorio: tabla con filas desplegables ---------- */
// opt: columnas secundarias que se ocultan en pantallas medianas (siguen en el detalle).
const COLUMNAS = [
  [''], ['Lista'], ['ID'], ['Línea'], ['Estado'], ['Observación'], ['Tipo de baja', 'opt'], ['Negocio', 'opt2'],
  ['Deuda', 'opt2'], ['OTRS', 'opt'], ['Creado', 'opt'], ['Fin RPA'], ['Flujo RPA'],
];

function Tabla({ results, onEditar }) {
  // La primera fila viene abierta: si solo hay una gestión, se ve todo sin clics.
  const [abiertas, setAbiertas] = useState(() => new Set(results.slice(0, 1).map(clave)));
  const alternar = (k) => setAbiertas((prev) => {
    const s = new Set(prev);
    if (s.has(k)) s.delete(k); else s.add(k);
    return s;
  });

  return (
    <div className="dg-table-wrap">
      <table className="dg-table">
        <thead>
          <tr>{COLUMNAS.map(([c, opt], i) => <th key={i} className={opt ? `dg-col-${opt}` : undefined}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const k = clave(r);
            const abierta = abiertas.has(k);
            return (
              <Fragment key={k}>
                <tr className={`dg-row${abierta ? ' open' : ''}`} onClick={() => alternar(k)}
                  onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), alternar(k))}
                  tabIndex={0} aria-expanded={abierta}>
                  <td className="dg-td-chev"><ChevronRight size={16} className="dg-row-chev" /></td>
                  <td><ListaTag r={r} conNombre={false} /></td>
                  <td className="font-mono">{r.id}</td>
                  <td className="font-mono">{r.phone_number || '—'}</td>
                  <td><Badge color={colorBaja(r.baja_realizada)}>{r.baja_realizada || 'Sin estado'}</Badge></td>
                  <td className="dg-td-obs" title={r.observaciones || ''}>
                    {r.observaciones ? <div className="dg-clamp">{r.observaciones}</div> : <span className="text-text-dark">—</span>}
                  </td>
                  <td className="dg-col-opt">{r.tipo_baja !== 'N/A' ? r.tipo_baja : '—'}</td>
                  <td className="dg-col-opt2">{r.negocio || '—'}</td>
                  <td className="dg-col-opt2">{r.deuda_pendiente || '—'}</td>
                  <td className="dg-col-opt">{r.otrs || '—'}</td>
                  <td className="dg-td-fecha dg-col-opt">{fecha(r.created) || '—'}</td>
                  <td className="dg-td-fecha">{fecha(r.fin_rpa) || '—'}</td>
                  <td>{r.estado ? <Badge color={colorFlujo(r.estado)}>{textoFlujo(r.estado, true)}</Badge> : '—'}</td>
                </tr>
                {abierta && (
                  <tr className="dg-detail">
                    <td colSpan={COLUMNAS.length}>
                      <div className="dg-detail-head">
                        <ListaTag r={r} />
                        <span className="text-text-dim text-xs">ID {r.id} · Línea {r.phone_number || 'N/A'}</span>
                      </div>
                      <div className="dg-detail-body">
                        <div>
                          <Observacion r={r} onEditar={onEditar} />
                          <div className="dg-grid"><CamposClave r={r} /></div>
                          <Flujo r={r} />
                        </div>
                        {r.campos?.length > 0 && (
                          <div>
                            <div className="dg-dato-label" style={{ marginBottom: '0.5rem' }}>
                              Todos los campos ({r.campos.length})
                            </div>
                            <TodosLosCampos campos={r.campos} />
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default function DiagnosticoModal({
  query, setQuery, modo, setModo, results, loading, error, searched, onSearch, onClose, onEditar,
}) {
  const actual = MODOS.find((m) => m.id === modo) || MODOS[0];
  const n1 = results.filter((r) => r.lista === 'gestion_baja').length;
  const n2 = results.length - n1;
  // Clave de la búsqueda: al buscar de nuevo, la tabla se reinicia (primera fila abierta).
  const busqueda = results.map(clave).join('|');

  return (
    <Modal
      title="Diagnóstico de Línea"
      icon={<FileSearch size={16} className="text-white" />}
      subtitle="Consulta el estado, la observación y todos los datos de una línea en Lista 1 y Lista 2."
      onClose={onClose}
      size="wide"
      inline
    >
      <div className="dg-search">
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

        <form onSubmit={onSearch} className="dg-search-form">
          <input
            type="text"
            inputMode="numeric"
            autoFocus
            placeholder={actual.placeholder}
            value={query}
            onChange={(e) => setQuery(e.target.value.replace(/\D/g, ''))}
            className="modal-input"
            aria-label={actual.label}
          />
          <button type="submit" className="btn-primary px-6 shrink-0" disabled={loading || !query}>
            {loading ? <RefreshCw className="animate-spin w-5 h-5" /> : <Search size={16} />}
            <span className="ml-2">Buscar</span>
          </button>
        </form>
      </div>
      <div className="text-[11px] text-text-dark mt-2">{actual.hint}</div>

      {error && (
        <div className="modal-error" role="alert">
          <AlertTriangle size={16} />
          {error}
        </div>
      )}

      <div className="mt-6">
        {searched && !loading && results.length === 0 && !error && (
          <div className="text-center text-text-dim text-sm py-8">
            No se encontró ninguna gestión con ese {modo === 'id' ? 'ID' : 'número de línea'}.
          </div>
        )}

        {results.length > 0 && (
          <>
            <div className="text-xs text-text-dim mb-3">
              {results.length} gestión{results.length === 1 ? '' : 'es'} encontrada{results.length === 1 ? '' : 's'}
              {' · '}Lista 1: {n1} · Lista 2: {n2} · la más reciente primero
              <span className="dg-only-desktop"> · clic en una fila para ver u ocultar su detalle</span>
            </div>
            <div className="dg-only-desktop"><Tabla key={busqueda} results={results} onEditar={onEditar} /></div>
            <div className="dg-only-mobile space-y-6">
              {results.map((r) => <Tarjeta key={clave(r)} r={r} onEditar={onEditar} />)}
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
