/** Convierte las filas de la tabla al formato que espera POST /exportar/gestiones. */
const pick = (f, ...keys) => {
  for (const k of keys) {
    const v = f?.[k];
    if (v !== undefined && v !== null && v !== '') return String(v).replace(/\.0$/, '');
  }
  return '';
};

export function filaExportable(item) {
  const f = item?.fields || {};
  const esL1 = String(item?.list || '').includes('Lista 1');
  return {
    id: item?.id,
    lista: esL1 ? 'Lista 1 - Gestión Baja' : 'Lista 2 - Migración Post a Pre',
    linea: item?.phone_number,
    creado: f.Created || item?.created,
    estado: item?.status,
    baja_realizada: pick(f, 'eBajaRealizada', 'BajaRealizada'),
    tipo_baja: item?.tipo_baja === 'N/A' ? '' : item?.tipo_baja,
    negocio: esL1 ? (String(f.eServicio || '').includes('B2B') ? 'B2B' : 'B2C') : pick(f, 'eTipoNegocio') || 'B2C',
    deuda: pick(f, 'eDeudaPendiente', 'DeudaPendiente'),
    observaciones: pick(f, 'Observaciones'),
    otrs: pick(f, 'sOTRS'),
    fin_rpa: pick(f, 'Fecha_x0020_y_x0020_Hora_x0020_F', 'FechayHoraFinEjecuci_x00f3_nBaja'),
  };
}

/** Texto legible de los filtros activos, para la hoja "Filtros" del Excel. */
export function describirFiltros({ statusFilter, fromDate, toDate, listFilter, searchTerm }) {
  const fmt = (d) => d.split('-').reverse().join('/');
  const partes = [statusFilter === 'pendiente' ? 'Pendientes' : 'Procesados'];
  if (fromDate || toDate) partes.push(`Fechas: ${fromDate ? fmt(fromDate) : '…'} a ${toDate ? fmt(toDate) : '…'}`);
  if (listFilter !== 'todos') partes.push(listFilter === 'lista1' ? 'Solo Lista 1' : 'Solo Lista 2');
  if (searchTerm.trim()) partes.push(`Búsqueda: "${searchTerm.trim()}"`);
  return partes.join(' · ').slice(0, 300);
}
