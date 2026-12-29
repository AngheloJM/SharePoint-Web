import { useCallback, useEffect, useState } from 'react';
import { useAuth } from './features/auth/useAuth';
import LoginForm from './features/auth/LoginForm';
import { useTheme } from './features/theme/useTheme';
import { useItems } from './features/items/useItems';
import FilterBar from './features/items/FilterBar';
import StatsGrid from './features/items/StatsGrid';
import ResultsTable from './features/items/ResultsTable';
import { useEditItem } from './features/edit-item/useEditItem';
import EditModal from './features/edit-item/EditModal';
import { useDiagnostico } from './features/diagnostico/useDiagnostico';
import DiagnosticoModal from './features/diagnostico/DiagnosticoModal';
import { useCargaMasiva } from './features/carga-masiva/useCargaMasiva';
import CargaMasivaModal from './features/carga-masiva/CargaMasivaModal';
import { useReporteMensual } from './features/reporte-mensual/useReporteMensual';
import ReporteMensualModal from './features/reporte-mensual/ReporteMensualModal';
import { useDashboard } from './features/dashboard/useDashboard';
import DashboardView from './features/dashboard/DashboardView';
import Sidebar, { VISTAS } from './components/layout/Sidebar';
import TopBar from './components/layout/TopBar';
import Footer from './components/layout/Footer';
import ErrorBanner from './components/ui/ErrorBanner';
import { useHashRoute } from './hooks/useHashRoute';

const RUTAS = VISTAS.map((v) => v.id);
const CLAVE_MENU = 'sidebar-colapsado';
const noop = () => {};

const App = () => {
  const { token, logout, login, loginData, setLoginData, loginLoading, loginError } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [ruta, ir] = useHashRoute(RUTAS, 'dashboard');
  const [colapsado, setColapsado] = useState(() => localStorage.getItem(CLAVE_MENU) === '1');
  const [menuMovil, setMenuMovil] = useState(false);

  const itemsState = useItems(token);
  const diag = useDiagnostico(token);
  // Tras guardar se refresca lo que esté a la vista: la tabla de Gestiones y/o el resultado de Diagnóstico.
  const { editingItem, editForm, setEditForm, savingEdit, editError, openEditModal, closeEditModal, handleSaveEdit } =
    useEditItem(token, async () => {
      if (ruta === 'diagnostico' && diag.diagSearched) await diag.handleDiagnostico();
      if (itemsState.hasSearched) await itemsState.fetchItems(true);
    });

  /** Diagnóstico entrega otra forma de datos: se adapta a la que espera el modal de edición. */
  const editarDesdeDiagnostico = useCallback((r) => openEditModal({
    id: r.id,
    lista: r.lista,
    phone_number: r.phone_number,
    fields: {
      eBajaRealizada: r.baja_realizada || '',
      eDeudaPendiente: r.deuda_pendiente || '',
      Observaciones: r.observaciones || '',
    },
  }), [openEditModal]);
  const carga = useCargaMasiva(token, () => itemsState.hasSearched && itemsState.fetchItems(true));
  const reporte = useReporteMensual(token);
  // El dashboard solo consulta (y se refresca) mientras su vista está abierta.
  const dash = useDashboard(token, ruta === 'dashboard');

  useEffect(() => localStorage.setItem(CLAVE_MENU, colapsado ? '1' : '0'), [colapsado]);

  const navegar = useCallback((r) => {
    ir(r);
    setMenuMovil(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [ir]);

  const verPendientes = useCallback(() => {
    itemsState.setStatusFilter('pendiente');
    navegar('gestiones');
  }, [itemsState, navegar]);

  if (!token) {
    return (
      <LoginForm
        loginData={loginData}
        setLoginData={setLoginData}
        loginError={loginError}
        loginLoading={loginLoading}
        onSubmit={login}
      />
    );
  }

  const vista = VISTAS.find((v) => v.id === ruta) || VISTAS[0];

  return (
    <div className={`app-shell${colapsado ? ' menu-colapsado' : ''}`}>
      <div className="bg-glow-top" />
      <div className="bg-glow-bottom" />

      <Sidebar
        ruta={ruta}
        onNavegar={navegar}
        colapsado={colapsado}
        onToggleColapsado={() => setColapsado((c) => !c)}
        abiertoMovil={menuMovil}
        onCerrarMovil={() => setMenuMovil(false)}
      />

      <div className="app-main">
        <TopBar vista={vista} theme={theme} onToggleTheme={toggleTheme} onLogout={logout} onAbrirMenu={() => setMenuMovil(true)} />

        <main className="app-content" key={ruta}>
          {ruta === 'dashboard' && <DashboardView dash={dash} onVerPendientes={verPendientes} />}

          {ruta === 'gestiones' && (
            <>
              {itemsState.error && <ErrorBanner message={itemsState.error} onRetry={() => itemsState.fetchItems(true)} />}
              <FilterBar
                loading={itemsState.loading}
                statusFilter={itemsState.statusFilter}
                setStatusFilter={itemsState.setStatusFilter}
                fromDate={itemsState.fromDate}
                setFromDate={itemsState.setFromDate}
                toDate={itemsState.toDate}
                setToDate={itemsState.setToDate}
                onSearch={() => itemsState.fetchItems(true)}
                elapsedTime={itemsState.elapsedTime}
              />
              {itemsState.hasSearched && (
                <>
                  <StatsGrid statusFilter={itemsState.statusFilter} hasSearched={itemsState.hasSearched} stats={itemsState.stats} />
                  <ResultsTable
                    hasSearched={itemsState.hasSearched}
                    loading={itemsState.loading}
                    searchTerm={itemsState.searchTerm}
                    setSearchTerm={itemsState.setSearchTerm}
                    listFilter={itemsState.listFilter}
                    setListFilter={itemsState.setListFilter}
                    setCurrentPage={itemsState.setCurrentPage}
                    sortConfig={itemsState.sortConfig}
                    onSort={itemsState.handleSort}
                    filteredAndSortedItems={itemsState.filteredAndSortedItems}
                    paginatedItems={itemsState.paginatedItems}
                    onEditItem={openEditModal}
                    currentPage={itemsState.currentPage}
                    totalPages={itemsState.totalPages}
                    lastUpdated={itemsState.lastUpdated}
                    exporting={itemsState.exporting}
                    onExportar={itemsState.exportarExcel}
                  />
                </>
              )}
            </>
          )}

          {ruta === 'diagnostico' && (
            <DiagnosticoModal
              query={diag.diagQuery}
              setQuery={diag.setDiagQuery}
              modo={diag.diagModo}
              setModo={diag.setDiagModo}
              results={diag.diagResults}
              loading={diag.diagLoading}
              error={diag.diagError}
              searched={diag.diagSearched}
              onSearch={diag.handleDiagnostico}
              onClose={noop}
              onEditar={editarDesdeDiagnostico}
            />
          )}

          {ruta === 'carga' && (
            <CargaMasivaModal
              fileName={carga.cargaFileName}
              preview={carga.cargaPreview}
              loading={carga.cargaLoading}
              error={carga.cargaError}
              result={carga.cargaResult}
              applying={carga.cargaApplying}
              onFileChange={carga.handleCargaFile}
              onDescargarNoReconocidas={carga.descargarNoReconocidas}
              onAplicar={carga.handleCargaAplicar}
              onClose={carga.openCarga /* en la vista, "Listo"/"Cancelar" vuelven a empezar */}
            />
          )}

          {ruta === 'reportes' && <ReporteMensualModal r={reporte} />}
        </main>

        <Footer />
      </div>

      {editingItem && (
        <EditModal
          item={editingItem}
          form={editForm}
          setForm={setEditForm}
          saving={savingEdit}
          error={editError}
          onSave={handleSaveEdit}
          onClose={closeEditModal}
        />
      )}
    </div>
  );
};

export default App;
