import { useCallback, useMemo, useState } from 'react';
import { api } from '../../api/client';

export const MESES = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
];

/** Date local → 'YYYY-MM-DD' (sin pasar por UTC, que correría el día). */
export function iso(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function parse(s) {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function formatear(s) {
  return s ? s.split('-').reverse().join('/') : '';
}

export function diasEntre(desde, hasta) {
  if (!desde || !hasta) return 0;
  return Math.round((parse(hasta) - parse(desde)) / 86400000) + 1;
}

/** Atajos de rango; cada uno devuelve [desde, hasta] en 'YYYY-MM-DD'. */
export const ATAJOS = [
  { id: 'hoy', label: 'Hoy', rango: (h) => [h, h] },
  { id: 'ayer', label: 'Ayer', rango: (h) => { const a = new Date(h); a.setDate(a.getDate() - 1); return [a, a]; } },
  { id: 'semana', label: 'Esta semana', rango: (h) => {
    const l = new Date(h); l.setDate(l.getDate() - ((l.getDay() + 6) % 7)); return [l, h]; } },
  { id: '7d', label: 'Últimos 7 días', rango: (h) => { const a = new Date(h); a.setDate(a.getDate() - 6); return [a, h]; } },
  { id: 'mes', label: 'Este mes', rango: (h) => [new Date(h.getFullYear(), h.getMonth(), 1), h] },
  { id: '30d', label: 'Últimos 30 días', rango: (h) => { const a = new Date(h); a.setDate(a.getDate() - 29); return [a, h]; } },
].map((a) => ({
  ...a,
  calcular: () => {
    const hoy = new Date();
    hoy.setHours(0, 0, 0, 0);
    return a.rango(hoy).map(iso);
  },
}));

const MAX_DIAS = 366;

export function useReporteMensual(token) {
  const hoy = new Date();
  const anterior = new Date(hoy.getFullYear(), hoy.getMonth() - 1, 1);

  const [showReporte, setShowReporte] = useState(false);
  const [modo, setModo] = useState('mes'); // 'mes' | 'rango'
  const [anio, setAnio] = useState(anterior.getFullYear());
  const [mes, setMes] = useState(anterior.getMonth() + 1); // 1-12; por defecto el mes pasado
  const [desde, setDesde] = useState(() => ATAJOS.find((a) => a.id === '7d').calcular()[0]);
  const [hasta, setHasta] = useState(() => iso(new Date()));
  const [reporteLoading, setReporteLoading] = useState(false);
  const [reporteError, setReporteError] = useState(null);
  const [reporteListo, setReporteListo] = useState(null);

  const errorRango = useMemo(() => {
    if (modo !== 'rango') return null;
    if (!desde || !hasta) return 'Elige ambas fechas.';
    if (desde > hasta) return '"Desde" no puede ser posterior a "Hasta".';
    if (diasEntre(desde, hasta) > MAX_DIAS) return `El rango no puede superar ${MAX_DIAS} días.`;
    return null;
  }, [modo, desde, hasta]);

  const aplicarAtajo = useCallback((atajo) => {
    const [d, h] = atajo.calcular();
    setDesde(d);
    setHasta(h);
  }, []);

  const openReporte = useCallback(() => {
    setShowReporte(true);
    setReporteError(null);
    setReporteListo(null);
  }, []);

  const closeReporte = useCallback(() => setShowReporte(false), []);

  const descargarReporte = useCallback(
    async (e) => {
      e?.preventDefault?.();
      if (errorRango) return;
      setReporteLoading(true);
      setReporteError(null);
      setReporteListo(null);
      try {
        const { blob, filename } =
          modo === 'mes'
            ? await api.reporteMensual(token, anio, mes)
            : await api.reporteRango(token, desde, hasta);
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
        setReporteListo(filename);
      } catch (err) {
        setReporteError(err.message);
      } finally {
        setReporteLoading(false);
      }
    },
    [modo, anio, mes, desde, hasta, errorRango, token]
  );

  return {
    showReporte,
    modo, setModo,
    anio, setAnio,
    mes, setMes,
    desde, setDesde,
    hasta, setHasta,
    aplicarAtajo,
    errorRango,
    reporteLoading,
    reporteError,
    reporteListo,
    openReporte,
    closeReporte,
    descargarReporte,
  };
}
