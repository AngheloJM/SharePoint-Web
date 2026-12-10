import { useCallback, useEffect, useState } from 'react';

/** Ruta simple por hash (#/dashboard, #/gestiones…): permite atrás/adelante y enlaces directos. */
export function useHashRoute(rutas, porDefecto) {
  const leer = useCallback(() => {
    const r = window.location.hash.replace(/^#\/?/, '');
    return rutas.includes(r) ? r : porDefecto;
  }, [rutas, porDefecto]);

  const [ruta, setRuta] = useState(leer);

  useEffect(() => {
    const onHash = () => setRuta(leer());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, [leer]);

  const ir = useCallback((r) => {
    if (window.location.hash !== `#/${r}`) window.location.hash = `/${r}`;
    setRuta(r);
  }, []);

  return [ruta, ir];
}
