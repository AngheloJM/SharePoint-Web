import { useState } from 'react';
import { ChevronDown, Inbox } from 'lucide-react';
import { Leyenda } from './charts';

const PERIODOS = [['hoy', 'Hoy'], ['30d', 'Últimos 30 días']];
const ESTADOS = [['Baja Observada', 'Observadas'], ['Baja Desestimada', 'Desestimadas']];

const fmt = (v) => v.toLocaleString('es-BO');

/**
 * Motivos de las bajas observadas o desestimadas, clasificados en el backend a partir del texto
 * de «Observaciones» que escribe el RPA. Hoy se refresca cada minuto; 30 días, cada 10 min.
 */
export default function MotivosObservacion({ hoy, ventana }) {
  const [periodo, setPeriodo] = useState('hoy');
  const [estado, setEstado] = useState('Baja Observada');
  const [abierto, setAbierto] = useState(null);

  const fuente = periodo === 'hoy'
    ? hoy && { gestionadas: hoy.total, por_estado: hoy.motivos }
    : ventana;
  const datos = fuente?.por_estado?.[estado];
  const motivos = datos?.motivos ?? [];
  const max = Math.max(1, ...motivos.map((m) => m.total));
  const nombre = ESTADOS.find(([id]) => id === estado)[1].toLowerCase();
  const tasaNum = fuente?.gestionadas ? (100 * (datos?.total ?? 0)) / fuente.gestionadas : null;
  const tasa = tasaNum == null ? null
    : tasaNum.toLocaleString('es-BO', { maximumFractionDigits: tasaNum < 10 ? 1 : 0 });
  const hayDetalle = motivos.some((m) => m.detalle.length > 0);

  let cuerpo;
  if (!fuente) {
    cuerpo = (
      <div className="viz-vacio">
        <Inbox size={22} />
        {periodo === '30d'
          ? 'Calculando los últimos 30 días… (≈1–2 min la primera vez; luego cada 10 min).'
          : 'Cargando…'}
      </div>
    );
  } else if (!motivos.length) {
    cuerpo = <div className="viz-vacio"><Inbox size={22} /> No hay bajas {nombre} en este período.</div>;
  } else {
    cuerpo = (
      <div className="viz-estados motivos-lista">
        {motivos.map((m) => {
          const conDetalle = m.detalle.length > 0;
          const expandido = abierto === m.clave;
          return (
            <div key={m.clave} className="motivo-item">
              <button
                type="button"
                className={`viz-estado-fila motivo-fila${conDetalle ? ' con-detalle' : ''}`}
                onClick={() => conDetalle && setAbierto(expandido ? null : m.clave)}
                aria-expanded={conDetalle ? expandido : undefined}
                title={`${m.motivo}: ${fmt(m.total)} (Lista 1: ${fmt(m.l1)} · Lista 2: ${fmt(m.l2)})`}
              >
                <span className="viz-estado-label motivo-label">
                  {conDetalle && <ChevronDown size={14} className={`motivo-chevron${expandido ? ' abierto' : ''}`} />}
                  {m.motivo}
                </span>
                <span className="viz-estado-track">
                  <span className="viz-estado-bar" style={{ width: `${(m.total / max) * 100}%` }}>
                    {m.l1 > 0 && <span className="viz-seg l1" style={{ flexGrow: m.l1 }} />}
                    {m.l2 > 0 && <span className="viz-seg l2" style={{ flexGrow: m.l2 }} />}
                  </span>
                </span>
                <span className="viz-estado-num tabular-nums">
                  {fmt(m.total)} <small className="motivo-pct">{m.pct.toLocaleString('es-BO')}%</small>
                </span>
              </button>
              {expandido && (
                <ul className="motivo-detalle animate-in">
                  {m.detalle.map((d) => (
                    <li key={d.texto}>
                      <span>{d.texto}</span>
                      <strong className="tabular-nums">{fmt(d.total)}</strong>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <section className="glass dash-card dash-wide animate-in" style={{ animationDelay: '0.12s' }}>
      <div className="dash-card-head">
        <div>
          <h3>Motivos de observación</h3>
          <p>
            {datos && fuente?.gestionadas
              ? <><strong>{fmt(datos.total)}</strong> {nombre} de {fmt(fuente.gestionadas)} gestionadas ({tasa}%)
                {periodo === '30d' && fuente.desde ? ` · ${fuente.desde.split('-').reverse().join('/')} a ${fuente.hasta.split('-').reverse().join('/')}` : ' · hoy'}</>
              : 'Clasificados según el texto de «Observaciones» que deja el RPA.'}
          </p>
        </div>
        <div className="motivos-controles">
          <div className="segmented-control segmented-sm" role="group" aria-label="Período">
            {PERIODOS.map(([id, label]) => (
              <button key={id} type="button" onClick={() => { setPeriodo(id); setAbierto(null); }}
                aria-pressed={periodo === id} className={periodo === id ? 'active' : ''}>{label}</button>
            ))}
          </div>
          <div className="segmented-control segmented-sm" role="group" aria-label="Estado">
            {ESTADOS.map(([id, label]) => (
              <button key={id} type="button" onClick={() => { setEstado(id); setAbierto(null); }}
                aria-pressed={estado === id} className={estado === id ? 'active' : ''}>{label}</button>
            ))}
          </div>
        </div>
      </div>
      {cuerpo}
      {motivos.length > 0 && (
        <div className="motivos-pie">
          <Leyenda />
          {hayDetalle && <span>Clic en un motivo con flecha para ver el detalle (planes).</span>}
        </div>
      )}
    </section>
  );
}
