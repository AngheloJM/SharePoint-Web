import { useState } from 'react';

export const SERIES = [
  { key: 'l1', label: 'Lista 1 · Gestión Baja' },
  { key: 'l2', label: 'Lista 2 · Migración' },
];

export function Leyenda() {
  return (
    <div className="viz-legend" aria-hidden="true">
      {SERIES.map((s) => (
        <span key={s.key}><i className={`viz-swatch ${s.key}`} />{s.label}</span>
      ))}
    </div>
  );
}

/** Techo "redondo" y par del eje, para que la marca del medio sea un entero (10 → 5, 30 → 15…). */
const techo = (max) => {
  if (max <= 4) return 4;
  if (max <= 10) return 10;
  const mag = 10 ** Math.floor(Math.log10(max));
  const t = Math.ceil(max / mag) * mag;
  return t % 2 ? t + mag : t;
};

/** Barras apiladas por hora (Lista 1 + Lista 2), con tooltip por barra y la hora actual marcada. */
export function GraficoPorHora({ porHora, horaActual }) {
  const [hover, setHover] = useState(null);
  const conDatos = porHora.filter((h) => h.l1 + h.l2 > 0).map((h) => h.hora);
  const desde = Math.min(7, ...conDatos);
  const hasta = Math.max(19, horaActual, ...conDatos);
  const horas = porHora.filter((h) => h.hora >= desde && h.hora <= hasta);
  const max = techo(Math.max(1, ...horas.map((h) => h.l1 + h.l2)));
  const ticks = [max, max / 2, 0];

  return (
    <div className="viz-hourly">
      <div className="viz-plot">
        <div className="viz-grid">
          {ticks.map((t) => (
            <div key={t} className="viz-gridline"><span>{Math.round(t)}</span></div>
          ))}
        </div>
        <div className="viz-bars" role="img"
          aria-label={`Gestiones por hora de hoy. Máximo ${Math.max(...horas.map((h) => h.l1 + h.l2))} en una hora.`}>
          {horas.map((h) => {
            const total = h.l1 + h.l2;
            const futuro = h.hora > horaActual;
            return (
              <div key={h.hora} className={`viz-col${h.hora === horaActual ? ' actual' : ''}${futuro ? ' futuro' : ''}`}
                onMouseEnter={() => setHover(h.hora)} onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(h.hora)} onBlur={() => setHover(null)} tabIndex={total ? 0 : -1}>
                <div className="viz-stack" style={{ height: `${(total / max) * 100}%` }}>
                  {h.l2 > 0 && <div className="viz-seg l2" style={{ flexGrow: h.l2 }} />}
                  {h.l1 > 0 && <div className="viz-seg l1" style={{ flexGrow: h.l1 }} />}
                </div>
                <div className="viz-xlabel">{h.hora}h</div>
                {hover === h.hora && (
                  <div className="viz-tooltip" role="tooltip">
                    <strong>{String(h.hora).padStart(2, '0')}:00 – {String(h.hora).padStart(2, '0')}:59</strong>
                    <span><i className="viz-swatch l1" />Lista 1: {h.l1}</span>
                    <span><i className="viz-swatch l2" />Lista 2: {h.l2}</span>
                    <span className="viz-tooltip-total">Total: {total}</span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** Barras horizontales: cada estado de hoy, dividido en Lista 1 y Lista 2, con su número al lado. */
export function BarrasEstado({ porEstado, iconos }) {
  const max = Math.max(1, ...porEstado.map((e) => e.total));
  if (!porEstado.length) return <div className="viz-vacio">Todavía no hay gestiones hoy.</div>;
  return (
    <div className="viz-estados">
      {porEstado.map((e) => {
        const Icono = iconos[e.estado];
        return (
          <div key={e.estado} className="viz-estado-fila"
            title={`${e.estado}: ${e.total} (Lista 1: ${e.l1} · Lista 2: ${e.l2})`}>
            <div className="viz-estado-label">
              {Icono && <Icono size={14} />} {e.estado.replace('Baja ', '').replace('Realizada por ', '')}
            </div>
            <div className="viz-estado-track">
              <div className="viz-estado-bar" style={{ width: `${(e.total / max) * 100}%` }}>
                {e.l1 > 0 && <div className="viz-seg l1" style={{ flexGrow: e.l1 }} />}
                {e.l2 > 0 && <div className="viz-seg l2" style={{ flexGrow: e.l2 }} />}
              </div>
            </div>
            <div className="viz-estado-num tabular-nums">{e.total.toLocaleString('es-BO')}</div>
          </div>
        );
      })}
    </div>
  );
}

/** Línea simple (una serie, su propia escala) para la evolución de pendientes. */
export function MiniLinea({ puntos, serie, etiqueta }) {
  const [hover, setHover] = useState(null);
  if (puntos.length < 2) return null;
  const vals = puntos.map((p) => p[serie]);
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const rango = max - min || 1;
  const W = 300;
  const H = 80;
  const xy = (p, i) => [(i / (puntos.length - 1)) * W, H - 6 - ((p[serie] - min) / rango) * (H - 12)];
  const d = puntos.map((p, i) => `${i ? 'L' : 'M'}${xy(p, i).join(',')}`).join(' ');
  const ultimo = puntos[puntos.length - 1];
  const h = hover != null ? puntos[hover] : null;
  return (
    <div className="viz-mini">
      <div className="viz-mini-head">
        <span><i className={`viz-swatch ${serie}`} />{etiqueta}</span>
        <strong className="tabular-nums">{ultimo[serie].toLocaleString('es-BO')}</strong>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="viz-mini-svg"
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(Math.round(((e.clientX - r.left) / r.width) * (puntos.length - 1)));
        }}>
        <path d={d} className={`viz-line ${serie}`} vectorEffect="non-scaling-stroke" />
        {h && <line x1={xy(h, hover)[0]} x2={xy(h, hover)[0]} y1="0" y2={H} className="viz-crosshair" vectorEffect="non-scaling-stroke" />}
      </svg>
      <div className="viz-mini-foot">
        {h ? `${h.t.slice(11, 16)} → ${h[serie].toLocaleString('es-BO')}` : `mín ${min.toLocaleString('es-BO')} · máx ${max.toLocaleString('es-BO')}`}
      </div>
    </div>
  );
}
