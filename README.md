# SharePoint Reporting Dashboard

Dashboard web para **visualizar y gestionar** las líneas de baja/migración registradas en
SharePoint (vía Microsoft Graph). Permite consultar pendientes/procesados, **editar** el resultado
de cada gestión, **diagnosticar** una línea por ID o número, y hacer **carga masiva** desde Excel.

## 📁 Estructura del proyecto

Son **dos aplicaciones independientes** en el mismo repo: una API REST (backend) y un SPA que le
pega por HTTP (frontend). Cada una tiene su propia arquitectura interna:

```
backend/                   API REST (FastAPI) — arquitectura hexagonal
  domain/                  entidades y reglas de negocio del núcleo (SharePointItem, puertos)
  application/             casos de uso (filtrar, actualizar, diagnosticar, carga masiva)
  infrastructure/          implementaciones técnicas (Microsoft Graph: lectura/escritura, auth)
  presentation/            api.py — los endpoints HTTP
  scripts/                 utilidades para inspeccionar listas y esquemas de SharePoint
  tests/                   pruebas unitarias (pytest) de las reglas de negocio

frontend/                  SPA (React + Vite) — arquitectura por features
  src/api/                 cliente HTTP único (auth, manejo de sesión expirada, errores)
  src/components/ui/       piezas de UI compartidas (Modal accesible, StatCard, etc.)
  src/components/layout/   Header, Footer
  src/features/            una carpeta por capacidad: auth, items, edit-item, diagnostico,
                            carga-masiva — cada una con su hook de estado y sus componentes
  src/App.jsx              compone las features, sin lógica de negocio propia
```

El backend no sabe nada del frontend: solo expone JSON. El frontend solo conoce la URL del backend
(`VITE_API_URL`) y le habla por `fetch`.

## ✨ Funcionalidades

La web se organiza con un **menú lateral** (se contrae en escritorio; en móvil es un panel deslizable)
y una vista por sección: Dashboard (`#/dashboard`, vista principal), Gestiones, Diagnóstico,
Cargar Excel y Reportes.

- **Dashboard en tiempo real** (`GET /dashboard`): pendientes de Lista 1 y Lista 2, gestionadas y
  procesadas hoy, última ejecución del RPA, gestiones por hora, resultado del día por estado y
  evolución de pendientes. La actividad de hoy se recalcula cada 60 s; las pendientes, en segundo
  plano cada 10 min. Las pendientes de Lista 1 y Lista 2 se cuentan solo sobre gestiones creadas en el
  mes en curso (desde el día 1 a las 00:00 hora Bolivia); las de meses anteriores sin estado se deben a
  datos modificados o eliminados por los usuarios en SharePoint. La evolución se guarda en
  memoria y se reinicia si el servidor se duerme o reinicia.
- **Motivos de observación** (en el Dashboard y en la hoja «Motivos» del reporte): clasifica el texto de
  «Observaciones» que deja el RPA (deuda, IDCTL en COR, plan fuera de catálogo, portabilidad…) con reglas en
  `backend/application/use_cases/motivos_observacion.py`. En el Dashboard se ve hoy (cada minuto) y los
  últimos 30 días (en segundo plano cada 10 min), para observadas y desestimadas, con detalle de planes.
- **Gestiones**: se elige estado (Pendientes / Procesados) y rango Desde/Hasta y se pulsa
  **Consultar**; recién entonces aparece la tabla, con filtro local por Lista 1 / Lista 2 y búsqueda
  por ID, línea o título.
- **Edición** (write-back a SharePoint, `PATCH /items/{id}?lista=l1|l2`): en Lista 1, Baja Realizada, Deuda
  Pendiente y Observaciones; en Lista 2, solo Observaciones. Se edita desde la tabla de Gestiones o desde
  Diagnóstico (botón «Editar» junto a la observación, ideal para buscar por ID).
- **Diagnóstico** de una línea, eligiendo buscar por **número de línea** o por **ID de SharePoint**
  (`GET /diagnostico?q=&modo=linea|id`). Busca en Lista 1 y Lista 2 y muestra, por cada gestión, su
  lista (número y nombre), estado (Procesada / Observada / vacío…), observación, OTRS, tipo de baja,
  deuda, fechas del RPA, todos sus campos y, en Lista 1, los campos del flujo que no cumplen.
- **Carga masiva** desde Excel/CSV: marca muchas líneas a la vez con previsualización, exportación
  de las no reconocidas a CSV y reporte de resultados. Ver la tabla de reglas más abajo.
- **Reporte de bajas** en Excel, por mes (`GET /reportes/mensual?anio=&mes=`) o por rango de fechas
  (`GET /reportes/rango?desde=YYYY-MM-DD&hasta=YYYY-MM-DD`, máx. 366 días). En la web se elige con
  una cuadrícula de meses o con atajos (Hoy, Ayer, Esta semana, Últimos 7/30 días, Este mes) y
  calendario Desde/Hasta. Contiene las bajas gestionadas en el período
  (Lista 1 + Lista 2) por estado, lista, tipo de baja y B2B/B2C, por día, observaciones, ingresos
  del período y detalle. Una gestión cuenta en el período por su *Fecha y Hora Fin Ejecución Baja_RPA*; si no
  la tiene (marcada a mano), por su última modificación. Hora de Bolivia (UTC-4).
- **Exportar Excel** de la tabla (`POST /exportar/gestiones`): descarga todas las filas que se ven con
  los filtros actuales (no solo la página), con hojas Gestiones, Resumen y Filtros.
- **Tema claro/oscuro** con la paleta «Grafito + Medianoche»: oscuro azul medianoche profundo y claro
  gris grafito con menú lateral oscuro. Sigue el sistema, se recuerda por navegador y es responsive.

> Ideas y mejoras planificadas (reporte mensual automático, IA sobre observaciones, alertas…):
> ver [IDEAS_A_FUTURO.md](IDEAS_A_FUTURO.md).

## 🔐 Autenticación

Login protegido por **JWT**. El usuario ingresa credenciales (definidas en variables de entorno),
el backend devuelve un token y el frontend lo envía en cada petición.

La conexión con SharePoint usa **Microsoft Graph** con `client_credentials` (app registrada en
Azure). Para **escribir** (edición / carga masiva) la app necesita el permiso de aplicación
**`Sites.ReadWrite.All`** con consentimiento de administrador.

## 🔍 Lógica de filtrado (Lista 1 = "Gestión Baja de Servicio Móvil u Hogar")

Una línea se considera **Pendiente** cuando cumple TODO:

- `eServicio` ∈ {`Móvil`, `Móvil B2B`}
- `eRetencionEfectiva` = `NO`
- `eTipoGestion` = `Se deriva para Baja`
- `eBajaRealizada` vacío (aún sin baja)
- `eFormularioPendiente` = `Formulario Regularizado`
- `eDeudaPendiente` = `Sin Deuda`
- `eRegularizadoCompleto` = `Se deriva para RPA`
- `nLineaCodigoHogar` presente y numérico (es "la línea" que se muestra)

Una línea **candidata** a la que le falta uno de los 3 últimos campos del flujo se clasifica como
**"Mal cargada"** (visible en Diagnóstico). Lista 2 ("Ejecución Migración PostPago a PrePago") es
de **solo lectura** por ahora.

## 📋 Reglas de clasificación de "Estado" en carga masiva

Al subir un Excel/CSV en **Cargar Excel**, el sistema lee la columna **Estado** de cada fila y
decide qué escribir en SharePoint (ver `backend/application/use_cases/carga_masiva.py::clasificar_estado`).
La comparación no distingue mayúsculas/minúsculas ni espacios extra. **El orden importa**: si un
estado encaja en varias reglas, gana la de más arriba (por eso `OBSERVADO COMO DEUDA PENDIENTE` se
trata como Deuda, no como Observada simple).

| Estado en el Excel | Qué escribe en SharePoint | Categoría |
|---|---|---|
| `PROCESADO` o `PROCESA` | `eBajaRealizada = Baja Procesada` | Procesada |
| Contiene `DEUDA`, `NO PAG` o `FACTURA` | `eBajaRealizada = Baja Observada` + `eDeudaPendiente = Con Deuda` + Observaciones | Observada + Deuda |
| Contiene `PORT OUT`, `PORTOUT`, `EN PO`, o es `PO` | `eBajaRealizada = Baja Desestimada` + Observaciones | Desestimada |
| Empieza con `OBSERVAD` | `eBajaRealizada = Baja Observada` + Observaciones | Observada |
| `PENDIENTE PROCESAR` o vacío | No se escribe nada | Ignorada |
| Cualquier otro texto | No se escribe nada; se reporta y puede descargarse en CSV | No reconocido |

La identificación de la fila usa la columna **ID** (ID de SharePoint); la columna de línea/celular es
solo informativa en la previsualización. Nada se escribe hasta pulsar **Aplicar**.

## ⚙️ Variables de entorno (`.env`)

Copia `.env.example` a `.env` y completa:

| Variable | Descripción |
|---|---|
| `SP_SITE_ID` | ID del sitio de SharePoint |
| `SP_LIST_ID` | ID de la Lista 1 (Gestión) |
| `SP_LIST_ID_2` | ID de la Lista 2 (Migración) |
| `TENANT_ID`, `CLIENT_ID`, `CLIENT_SECRET` | Credenciales de la app de Azure |
| `GRAPH_SCOPE` | `https://graph.microsoft.com/.default` |
| `JWT_SECRET_KEY` | Frase secreta para firmar los tokens de sesión |
| `DASHBOARD_USER`, `DASHBOARD_PASSWORD` | Credenciales del login del dashboard |
| `ALLOWED_ORIGINS` | URL(s) del frontend permitidas (CORS), separadas por coma |

> ⚠️ `JWT_SECRET_KEY`, `DASHBOARD_USER`, `DASHBOARD_PASSWORD` y `ALLOWED_ORIGINS` son **obligatorias**:
> la API falla al arrancar si faltan, en vez de usar valores por defecto inseguros. `ALLOWED_ORIGINS`
> tampoco acepta `*` (la API usa credenciales, incompatible con un origen comodín).

## 💻 Correr en local

**Backend** (Python 3.11+):

```bash
cd backend
pip install -r requirements.txt
uvicorn presentation.api:app --reload --port 8000
```

**Frontend** (Node 18+):

```bash
cd frontend
npm install
npm run dev
```

El frontend usa `VITE_API_URL` para apuntar al backend (en local, configúralo a
`http://localhost:8000` o usa un proxy de Vite).

### Con Docker Compose

```bash
docker-compose up --build
```

Backend en el puerto 8000 y frontend en el 3000.

## 🌐 Despliegue en Render

- **Backend**: `backend/Dockerfile` (Root/Context Directory = `backend`).
- **Frontend**: `frontend/Dockerfile` (Root/Context Directory = `frontend`).
- Configura todas las variables de entorno de arriba. En el frontend, `VITE_API_URL` debe apuntar
  a la URL pública del backend.

> Si vienes de la estructura anterior (todo en la raíz + `dashboard-viewer/`), actualiza el Root
> Directory de ambos servicios en Render a `backend` y `frontend` respectivamente.

## ✅ Pruebas y calidad

**Backend**:

```bash
cd backend
pip install -r requirements-dev.txt
ruff check .        # lint
pytest               # tests unitarios (tests/)
```

Los tests cubren las reglas de negocio más sensibles: la clasificación de "Estado" en carga masiva
(`backend/tests/test_carga_masiva.py`) y las reglas de candidatura/pendiente/mal cargada de
`SharePointItem` (`backend/tests/test_sharepoint_item.py`). Un cambio en esas reglas debe venir
acompañado de un test.

**Frontend**: `cd frontend && npm run build` valida que el bundle compile sin errores.

Ambos se ejecutan automáticamente en GitHub Actions en cada push/PR a `master`
(`.github/workflows/ci.yml`).

## 🛠️ Utilidades (`backend/scripts/`)

- `list_available_lists.py`: lista todas las listas del sitio de SharePoint.
- `inspect_list_schema.py`: muestra los campos internos y ejemplos de datos de las listas.

Se ejecutan con `backend/` como raíz en el `PYTHONPATH`, p. ej. (desde `backend/`):
`PYTHONPATH=. python scripts/inspect_list_schema.py`.

---

_Desarrollo por Shoshan-anjo_
