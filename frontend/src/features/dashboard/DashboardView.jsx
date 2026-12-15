import {
  Hourglass, CheckCircle2, AlertTriangle, XCircle, Share2, Bot, Inbox, RefreshCw, Activity, Info,
} from 'lucide-react';
import StatCard from '../../components/ui/StatCard';
import { BarrasEstado, GraficoPorHora, Leyenda, MiniLinea } from './charts';
import MotivosObservacion from './MotivosObservacion';

const ICONOS_ESTADO = {
  'Baja Procesada': CheckCircle2,
  'Baja Observada': AlertTriangle,
  'Baja Desestimada': XCircle,
  'Baja Realizada por Otro Canal': Share2,
};

const hora = (iso) => (iso ? iso.slice(11, 16) : '—');
const n = (v) => (typeof v === 'number' ? v : null);

function minutosDesde(iso) {
  if (!iso) return null;
  const [d, t] = iso.split('T');
  const [y, m, dd] = d.split('-').map(Number);
  const [hh, mm, ss] = t.split(':').map(Number);
  return Math.round((Date.now() - new Date(y, m - 1, dd, hh, mm, ss || 0).getTime()) / 60000);
}

function Skeleton({ alto = 120 }) {
  return <div className="skeleton" style={{ height: alto }} />;
}

export default function DashboardView({ dash, onVerPendientes }) {
  const { datos, error, cargando, ultimaCarga, recargar } = dash;
  const hoy = datos?.hoy;
  const pend = datos?.pendientes;
  const estado = (e) => hoy?.por_estado.find((x) => x.estado === e)?.total ?? 0;
  const procesadas = estado('Baja Procesada');
  const minRpa = minutosDesde(hoy?.ultima_ejecucion_rpa);
  const horaActual = new Date().getHours();

  return (
    <div className="dashboard-view">
      <div className="live-bar animate-in">
        <span className={`live-dot${error ? ' error' : ''}`} />
        <span className="live-text">{error ? 'Sin conexión' : 'En vivo'}</span>
        <span className="text-text-dark text-xs">
          {ultimaCarga ? `Actualizado ${ultimaCarga.toLocaleTimeString('es-BO', { hour: '2-digit', minute: '2-digit', second: '2-digit' })} · se refresca cada minuto` : 'Cargando datos…'}
        </span>
        <button className="rp-icon-btn ml-auto" onClick={recargar} disabled={cargando} title="Actualizar ahora" aria-label="Actualizar ahora">
          <RefreshCw size={16} className={cargando ? 'animate-spin' : ''} />
        </button>
      </div>

      {error && (
        <div className="modal-error" role="alert" style={{ marginTop: 0, marginBottom: '1rem' }}>
          <AlertTriangle size={16} /> {error}
        </div>
      )}

      {/* Pendientes: lo más importante, arriba */}
      <div className="dash-kpis">
        <button className="kpi-link" onClick={onVerPendientes} title="Ver las pendientes en Gestiones">
          <StatCard icon={<Hourglass />} label="Pendientes · Lista 1" value={n(pend?.l1)} color="var(--serie-l1)" delay="0.05s"
            hint={pend ? `${pend.mal_cargadas_l1.toLocaleString('es-BO')} mal cargadas · últimos ${pend.ventana_l1_dias} días` : 'Calculando… (≈1 min la primera vez)'} />
        </button>
        <button className="kpi-link" onClick={onVerPendientes} title="Ver las pendientes en Gestiones">
          <StatCard icon={<Hourglass />} label="Pendientes · Lista 2" value={n(pend?.l2)} color="var(--serie-l2)" delay="0.1s"
            hint={pend ? `Actualizado ${hora(pend.actualizado)} · cada 10 min` : 'Calculando…'} />
        </button>
        <StatCard icon={<Activity />} label="Gestionadas hoy" value={n(hoy?.total)} color="var(--primary)" delay="0.15s"
          hint={hoy ? `Ingresaron hoy: ${(hoy.ingresos.l1 + hoy.ingresos.l2).toLocaleString('es-BO')}` : null} />
        <StatCard icon={<CheckCircle2 />} label="Procesadas hoy" value={hoy ? procesadas : null} color="var(--success)" delay="0.2s"
          share={hoy?.total ? procesadas / hoy.total : null}
          hint={hoy?.total ? `${Math.round((procesadas / hoy.total) * 100)}% de lo gestionado` : null} />
        <StatCard icon={<Bot />} label="Última ejecución RPA" value={null} color="var(--secondary)" delay="0.25s"
          hint={hoy?.ultima_ejecucion_rpa
            ? [minRpa != null && minRpa >= 0 ? `Hace ${minRpa} min` : null,
              hoy.duracion_promedio_min ? `${hoy.duracion_promedio_min} min por baja` : null].filter(Boolean).join(' · ') || 'Hoy'
            : 'Sin ejecuciones hoy'}
          texto={hoy ? hora(hoy.ultima_ejecucion_rpa) : null} />
      </div>

      <div className="dash-grid">
        <section className="glass dash-card dash-wide animate-in" style={{ animationDelay: '0.1s' }}>
          <div className="dash-card-head">
            <div>
              <h3>Gestiones por hora · hoy</h3>
              <p>Bajas con resultado, según la hora en que terminó el RPA (o se marcó a mano).</p>
            </div>
            <Leyenda />
          </div>
          {hoy ? <GraficoPorHora porHora={hoy.por_hora} horaActual={horaActual} /> : <Skeleton alto={220} />}
        </section>

        <MotivosObservacion hoy={hoy} ventana={datos?.motivos_ventana} />

        <section className="glass dash-card animate-in" style={{ animationDelay: '0.15s' }}>
          <div className="dash-card-head">
            <div>
              <h3>Resultado de hoy</h3>
              <p>Por estado; la barra se divide en Lista 1 y Lista 2.</p>
            </div>
          </div>
          {hoy ? <BarrasEstado porEstado={hoy.por_estado} iconos={ICONOS_ESTADO} /> : <Skeleton alto={160} />}
        </section>

        <section className="glass dash-card animate-in" style={{ animationDelay: '0.2s' }}>
          <div className="dash-card-head">
            <div>
              <h3>Evolución de pendientes</h3>
              <p>Una muestra cada 10 min mientras el servidor está activo.</p>
            </div>
          </div>
          {datos?.historial?.length >= 2 ? (
            <div className="viz-minis">
              <MiniLinea puntos={datos.historial} serie="l1" etiqueta="Lista 1" />
              <MiniLinea puntos={datos.historial} serie="l2" etiqueta="Lista 2" />
            </div>
          ) : (
            <div className="viz-vacio">
              <Inbox size={22} />
              La curva aparece desde la segunda muestra (≈10 min). Si el servidor se reinicia, empieza de nuevo.
            </div>
          )}
        </section>
      </div>

      <p className="dash-nota">
        <Info size={13} /> Las pendientes de Lista 1 se cuentan sobre gestiones creadas en los últimos{' '}
        {pend?.ventana_l1_dias ?? 120} días (la lista tiene ~100.000 registros históricos). Para revisar más atrás usa
        Gestiones con un rango de fechas.
      </p>
    </div>
  );
}
