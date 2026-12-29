import logging
import os
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, Field

from application.use_cases.carga_masiva import CargaMasivaUseCase, parsear_excel
from application.use_cases.dashboard import DashboardService
from application.use_cases.diagnosticar_linea import DiagnosticarUseCase
from application.use_cases.diagnosticar_linea import detalle as detalle_diagnostico
from application.use_cases.exportar_gestiones import MAX_FILAS, construir_exportacion
from application.use_cases.get_filtered_items import GetFilteredItemsUseCase
from application.use_cases.reporte_mensual import MAX_DIAS_RANGO, MESES, TZ_BOLIVIA, ReporteMensualUseCase
from application.use_cases.update_item import UpdateItemUseCase, ValidacionError
from domain.ports.sharepoint_writer import SharePointPermissionError
from infrastructure.reports.excel_reporte_mensual import escribir_reporte_mensual
from infrastructure.sharepoint.graph_sharepoint_reader import GraphSharePointReader
from infrastructure.sharepoint.graph_sharepoint_writer import GraphSharePointWriter

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("sharepoint_api")


def _require_env(name: str) -> str:
    """Lee una variable de entorno obligatoria; falla el arranque si no está definida.

    Evitamos defaults como 'admin123' o una clave JWT fija en el código: si Render
    (u otro entorno) omite la variable, preferimos que la app no arranque a que
    quede corriendo con credenciales triviales y públicas.
    """
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Variable de entorno requerida '{name}' no está definida. "
            "Revisa tu .env o la configuración del servicio."
        )
    return value


# Security Configuration
SECRET_KEY = _require_env("JWT_SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# Single User Credentials (defined in Render)
DASHBOARD_USER = _require_env("DASHBOARD_USER")
DASHBOARD_PASSWORD = _require_env("DASHBOARD_PASSWORD")

_allowed_origins_raw = os.getenv("ALLOWED_ORIGINS", "")
ALLOWED_ORIGINS = [o.strip() for o in _allowed_origins_raw.split(",") if o.strip()]
if not ALLOWED_ORIGINS:
    raise RuntimeError(
        "Variable de entorno 'ALLOWED_ORIGINS' no está definida. "
        "Especifica el/los origen(es) del frontend separados por coma (nunca '*' con credenciales)."
    )
if "*" in ALLOWED_ORIGINS:
    raise RuntimeError(
        "'ALLOWED_ORIGINS' no puede incluir '*': la API usa cookies/credenciales, "
        "lo que además los navegadores rechazan combinado con un origen comodín."
    )

app = FastAPI(title="SharePoint Reporting API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Sin esto el navegador no deja leer el nombre del archivo de las descargas (otro origen).
    expose_headers=["Content-Disposition"],
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except JWTError:
        raise credentials_exception

@app.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    if form_data.username != DASHBOARD_USER or form_data.password != DASHBOARD_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": form_data.username})
    return {"access_token": access_token, "token_type": "bearer"}

def get_reader():
    return GraphSharePointReader()

def get_writer():
    return GraphSharePointWriter()

class UpdateItemBody(BaseModel):
    fields: Dict[str, Any]

class CargaMasivaBody(BaseModel):
    rows: List[Dict[str, Any]]

@app.get("/items", dependencies=[Depends(get_current_user)])
async def get_items(
    status: Optional[str] = Query(None, description="Filter by status: pendiente or procesado"),
    from_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    to_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: Optional[int] = Query(None, description="Max items to retrieve"),
    force_refresh: bool = Query(False, description="Ignore cache and force fetch"),
    reader: GraphSharePointReader = Depends(get_reader)
):
    try:
        # Lógica de Límite Inteligente
        # Si el usuario NO especifica límite explicitamente:
        # A) Con fecha: Le damos rienda suelta (50,000) porque el Smart Fetch cortará.
        # B) Sin fecha: Le ponemos el freno de mano (1,000) para seguridad.
        actual_limit = limit
        if actual_limit is None:
            actual_limit = 50000 if from_date else 1000

        use_case = GetFilteredItemsUseCase(reader)
        items = use_case.execute(
            status=status, 
            from_date=from_date, 
            to_date=to_date, 
            limit=actual_limit,
            force_refresh=force_refresh
        )
        
        return [
            {
                "id": item.id,
                "title": item.title,
                "list": item.source_list_display,
                "created": item.fecha_creacion.isoformat() if item.fecha_creacion else None,
                "status": (
                    "Pendiente" if item.es_pendiente()
                    else "Procesado" if item.es_procesado()
                    else "Desconocido"
                ),
                "tipo_baja": item.tipo_baja_display,
                "phone_number": item.phone_number,
                "fields": item.raw_fields
            } for item in items
        ]
    except Exception:
        logger.exception("Error al obtener items")
        raise HTTPException(status_code=500, detail="Error interno al obtener los items.")

@app.patch("/items/{item_id}", dependencies=[Depends(get_current_user)])
async def update_item(
    item_id: str,
    body: UpdateItemBody,
    lista: str = Query("l1", pattern="^l[12]$", description="l1 = Lista 1, l2 = Lista 2"),
    writer: GraphSharePointWriter = Depends(get_writer),
):
    try:
        use_case = UpdateItemUseCase(writer)
        resultado = use_case.execute(item_id=item_id, fields=body.fields, lista=lista)
        return {"id": item_id, "fields": resultado.get("fields", resultado)}
    except ValidacionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except SharePointPermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception:
        logger.exception("Error al actualizar item %s", item_id)
        raise HTTPException(status_code=500, detail="Error interno al actualizar el item.")

@app.get("/diagnostico", dependencies=[Depends(get_current_user)])
async def diagnostico(
    response: Response,
    q: str = Query(..., description="ID de SharePoint o número de línea a inspeccionar"),
    modo: str = Query("auto", pattern="^(auto|linea|id)$",
                      description="linea = por número de línea, id = por ID de SharePoint, auto = ambos"),
    reader: GraphSharePointReader = Depends(get_reader),
):
    try:
        items = DiagnosticarUseCase(reader).execute(q, modo)
        # Datos en vivo: que ni el navegador ni un proxy guarden la respuesta.
        response.headers["Cache-Control"] = "no-store"
        return [detalle_diagnostico(item) for item in items]
    except Exception:
        logger.exception("Error en diagnóstico (%s, %s)", q, modo)
        raise HTTPException(status_code=500, detail="Error interno al ejecutar el diagnóstico.")

@app.post("/carga-masiva/preview", dependencies=[Depends(get_current_user)])
async def carga_masiva_preview(file: UploadFile = File(...)):
    try:
        content = await file.read()
        return parsear_excel(content, file.filename or "")
    except Exception:
        logger.exception("Error al previsualizar carga masiva (%s)", file.filename)
        raise HTTPException(
            status_code=400,
            detail=(
                "No se pudo leer el archivo. Verifica que sea un .xlsx o .csv válido "
                "con columnas ID y Estado."
            ),
        )

@app.post("/carga-masiva/aplicar", dependencies=[Depends(get_current_user)])
async def carga_masiva_aplicar(
    body: CargaMasivaBody,
    writer: GraphSharePointWriter = Depends(get_writer),
):
    try:
        use_case = CargaMasivaUseCase(writer)
        return use_case.aplicar(body.rows)
    except SharePointPermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception:
        logger.exception("Error al aplicar carga masiva")
        raise HTTPException(status_code=500, detail="Error interno al aplicar la carga masiva.")

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx(contenido: bytes, nombre: str) -> Response:
    return Response(content=contenido, media_type=XLSX_MEDIA_TYPE,
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# Funciones síncronas a propósito: FastAPI las corre en un hilo aparte y la consulta
# (1-2 min) no bloquea al resto de la API.
@app.get("/reportes/mensual", dependencies=[Depends(get_current_user)])
def reporte_mensual(
    anio: int = Query(..., ge=2020, le=2100),
    mes: int = Query(..., ge=1, le=12),
    reader: GraphSharePointReader = Depends(get_reader),
):
    try:
        hojas = ReporteMensualUseCase(reader).execute(anio, mes)
        contenido = escribir_reporte_mensual(hojas, f"Reporte mensual de bajas — {MESES[mes - 1]} {anio}")
    except Exception:
        logger.exception("Error al generar el reporte mensual %s-%s", anio, mes)
        raise HTTPException(status_code=500, detail="Error interno al generar el reporte mensual.")
    return _xlsx(contenido, f"reporte_mensual_bajas_{anio}-{mes:02d}.xlsx")


@app.get("/reportes/rango", dependencies=[Depends(get_current_user)])
def reporte_rango(
    desde: date = Query(..., description="Primer día (YYYY-MM-DD), incluido"),
    hasta: date = Query(..., description="Último día (YYYY-MM-DD), incluido"),
    reader: GraphSharePointReader = Depends(get_reader),
):
    if desde > hasta:
        raise HTTPException(status_code=422, detail="La fecha 'desde' no puede ser posterior a 'hasta'.")
    if (hasta - desde).days >= MAX_DIAS_RANGO:
        raise HTTPException(status_code=422, detail=f"El rango no puede superar {MAX_DIAS_RANGO} días.")
    if desde.year < 2020:
        raise HTTPException(status_code=422, detail="Fecha 'desde' inválida.")
    try:
        hojas = ReporteMensualUseCase(reader).execute_rango(desde, hasta)
        titulo = f"Reporte de bajas — {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}"
        contenido = escribir_reporte_mensual(hojas, titulo)
    except Exception:
        logger.exception("Error al generar el reporte %s a %s", desde, hasta)
        raise HTTPException(status_code=500, detail="Error interno al generar el reporte.")
    return _xlsx(contenido, f"reporte_bajas_{desde:%Y-%m-%d}_a_{hasta:%Y-%m-%d}.xlsx")


class ExportarGestionesBody(BaseModel):
    filas: List[Dict[str, Any]] = Field(..., max_length=MAX_FILAS)
    filtros: str = Field("", max_length=300)


@app.post("/exportar/gestiones", dependencies=[Depends(get_current_user)])
def exportar_gestiones(body: ExportarGestionesBody):
    """Excel con las filas que el usuario tiene filtradas en la tabla (no consulta SharePoint)."""
    try:
        hojas = construir_exportacion(body.filas, body.filtros)
        ahora = datetime.now(TZ_BOLIVIA)
        contenido = escribir_reporte_mensual(hojas, f"Gestiones exportadas — {ahora:%d/%m/%Y %H:%M}")
    except Exception:
        logger.exception("Error al exportar %s gestiones", len(body.filas))
        raise HTTPException(status_code=500, detail="Error interno al exportar las gestiones.")
    return _xlsx(contenido, f"gestiones_{ahora:%Y-%m-%d_%H%M}.xlsx")


# Una sola instancia: guarda la última foto del dashboard en memoria del proceso.
dashboard_service = DashboardService(lambda: GraphSharePointReader())


@app.get("/dashboard", dependencies=[Depends(get_current_user)])
def dashboard(response: Response):
    """Actividad de hoy (≤ 60 s de antigüedad) + pendientes (calculadas en segundo plano cada 10 min)."""
    try:
        datos = dashboard_service.resumen()
    except Exception:
        logger.exception("Error al generar el dashboard")
        raise HTTPException(status_code=500, detail="Error interno al generar el dashboard.")
    response.headers["Cache-Control"] = "no-store"
    return datos


@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
