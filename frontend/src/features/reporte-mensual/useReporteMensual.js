import { useCallback, useState } from 'react';
import { api } from '../../api/client';

/** 'YYYY-MM' del mes anterior al actual (lo más habitual: cerrar el mes pasado). */
function mesAnterior() {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export function useReporteMensual(token) {
  const [showReporte, setShowReporte] = useState(false);
  const [periodo, setPeriodo] = useState(mesAnterior);
  const [reporteLoading, setReporteLoading] = useState(false);
  const [reporteError, setReporteError] = useState(null);
  const [reporteListo, setReporteListo] = useState(null);

  const openReporte = useCallback(() => {
    setShowReporte(true);
    setReporteError(null);
    setReporteListo(null);
  }, []);

  const closeReporte = useCallback(() => setShowReporte(false), []);

  const descargarReporte = useCallback(
    async (e) => {
      e?.preventDefault?.();
      const [anio, mes] = periodo.split('-').map(Number);
      if (!anio || !mes) return;
      setReporteLoading(true);
      setReporteError(null);
      setReporteListo(null);
      try {
        const { blob, filename } = await api.reporteMensual(token, anio, mes);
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
    [periodo, token]
  );

  return {
    showReporte,
    periodo,
    setPeriodo,
    reporteLoading,
    reporteError,
    reporteListo,
    openReporte,
    closeReporte,
    descargarReporte,
  };
}
