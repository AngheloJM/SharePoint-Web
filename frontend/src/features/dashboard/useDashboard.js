import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../api/client';

const INTERVALO_MS = 60_000; // la actividad de hoy se refresca cada minuto
const INTERVALO_CALCULANDO_MS = 15_000; // mientras el backend calcula pendientes por primera vez

/** Datos del dashboard con refresco automático (solo mientras la vista está abierta y la pestaña visible). */
export function useDashboard(token, activo) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [ultimaCarga, setUltimaCarga] = useState(null);
  const timer = useRef(null);

  const cargar = useCallback(async () => {
    setCargando(true);
    try {
      const d = await api.dashboard(token);
      setDatos(d);
      setError(null);
      setUltimaCarga(new Date());
      return d;
    } catch (err) {
      setError(err.message);
      return null;
    } finally {
      setCargando(false);
    }
  }, [token]);

  useEffect(() => {
    if (!activo || !token) return undefined;
    let cancelado = false;
    const ciclo = async () => {
      if (document.visibilityState === 'visible') {
        const d = await cargar();
        if (cancelado) return;
        const esperando = d && !d.pendientes && d.pendientes_calculando;
        timer.current = setTimeout(ciclo, esperando ? INTERVALO_CALCULANDO_MS : INTERVALO_MS);
      } else {
        timer.current = setTimeout(ciclo, 5_000);
      }
    };
    ciclo();
    const alVolver = () => {
      if (document.visibilityState === 'visible') {
        clearTimeout(timer.current);
        ciclo();
      }
    };
    document.addEventListener('visibilitychange', alVolver);
    return () => {
      cancelado = true;
      clearTimeout(timer.current);
      document.removeEventListener('visibilitychange', alVolver);
    };
  }, [activo, token, cargar]);

  return { datos, error, cargando, ultimaCarga, recargar: cargar, intervaloMs: INTERVALO_MS };
}
