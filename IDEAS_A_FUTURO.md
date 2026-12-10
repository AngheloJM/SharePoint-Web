# Ideas a futuro

Ideas para que el Visor de Gestiones haga más que consultar SharePoint. Nada de esto está
implementado todavía. Cada idea indica qué aporta, cómo se haría y qué falta decidir.

**Restricciones vigentes** (decididas el 10/12/2026):

- Render sigue en plan gratuito. El backend se duerme tras unos minutos sin uso.
- No se agrega base de datos externa. Para guardar algo se usan listas o bibliotecas de SharePoint.
- La tabla de Gestiones no carga datos al entrar; se mantiene el botón «Consultar».

---

## 1. Envío automático del reporte mensual ⭐ prioridad

**Qué aporta:** el día 2 o 3 de cada mes llega solo el Excel del mes anterior, sin que nadie
tenga que entrar a la web a descargarlo.

**Cómo se haría:**

1. **Disparador:** una tarea programada de GitHub Actions (`schedule`, cron). Es gratuita dentro
   de la cuota de minutos del repositorio. Se usa porque Render gratuito se duerme y no puede
   programar tareas por sí solo; la llamada de GitHub lo despierta. Hay que prever reintentos,
   porque el primer arranque tarda en torno a un minuto.
   - Ejemplo: día 2 a las 08:00 hora de Bolivia (12:00 UTC) → `cron: "0 12 2 * *"`.
2. **Endpoint nuevo en el backend,** por ejemplo `POST /automatizaciones/reporte-mensual`.
   - Se protege con un token de servicio propio, distinto del login de usuarios, guardado como
     secreto en GitHub y como variable de entorno en Render.
   - Reutiliza la lógica que ya existe en `execute_rango` / `escribir_reporte_mensual` para el mes
     anterior.
3. **Entrega.** Hay dos opciones; ambas usan Microsoft Graph, que el proyecto ya utiliza:
   - **Correo:** `sendMail` desde un buzón de servicio, con el Excel adjunto y un resumen en el
     cuerpo (procesadas, observadas, comparación con el mes anterior). Requiere el permiso de
     aplicación `Mail.Send`; conviene limitarlo a un solo buzón con una *application access
     policy*.
   - **Biblioteca de SharePoint:** sube el archivo a una carpeta «Reportes mensuales» y avisa por
     correo o Teams con el enlace. Deja un historial ordenado de todos los meses.
4. **Bitácora:** cada envío (fecha, mes, resultado y destinatarios) se registra en una lista de
   SharePoint para poder auditarlo.

**Alternativa sin código:** un flujo programado de Power Automate que llame al endpoint y envíe
el correo. Depende de las licencias disponibles.

**Por decidir:**

- Día y hora del envío.
- Destinatarios.
- Si se envía por correo, se guarda en SharePoint o ambas cosas.
- Si TI aprueba el permiso `Mail.Send`.

---

## 2. Inteligencia artificial sobre las observaciones ⭐ prioridad

### 2.1 Clasificar las observaciones

**Qué aporta:** el campo «Observaciones» es texto libre. La IA lo agruparía en causas, por
ejemplo:

- deuda pendiente;
- línea no encontrada;
- titular no coincide;
- error del RPA;
- cliente desiste;
- otros.

Con eso la web mostraría qué causas son las más frecuentes, su tendencia por semana o mes y una
acción sugerida para cada una.

**Cómo se haría:**

- Un proceso en segundo plano (o el mismo endpoint del reporte) toma las observaciones nuevas y
  las envía a un modelo de lenguaje, como la API de Claude, con una lista cerrada de categorías.
- El resultado se guarda, por ejemplo, en una columna nueva «Causa (IA)» de la misma lista de
  SharePoint, o en una lista aparte. Así se clasifica una sola vez y no se paga dos veces por el
  mismo texto.
- Vista nueva «Observaciones» con gráfico de causas y ejemplos de cada una.

### 2.2 Resúmenes de deuda y deudores

**Qué aporta:** saber qué líneas tienen deuda, cuántas se observan por deuda, si se repiten y cómo
evoluciona el monto o la cantidad mes a mes.

- Gran parte **no necesita IA:** se calcula con los campos que ya existen (`DeudaPendiente`,
  `eTipoNegocio` B2B/B2C, tipo de baja, estado, fechas) y con las líneas que aparecen en más de
  una gestión. Se mostraría como ranking y gráficos en el Dashboard o en el reporte mensual.
- **La IA aporta la redacción:** un párrafo del tipo «Este mes las observadas por deuda subieron
  25 %, concentradas en B2B; 14 líneas se repiten por tercera vez», incluido en el correo del
  reporte mensual.

### 2.3 Otras ideas con IA

- **Preguntas en lenguaje natural.** Por ejemplo: «¿cuántas bajas B2B quedaron observadas esta
  semana?». La IA solo traduce la pregunta a los filtros que ya existen y no ejecuta consultas
  libres.
- **Revisión inteligente del Excel de carga masiva.** Antes de aplicar, detecta columnas mal
  nombradas, números con formato incorrecto y duplicados.
- **Detección de anomalías.** Avisa si el ritmo del día está muy por debajo de lo habitual para
  esa hora.

### Protección de datos (obligatorio antes de cualquier idea con IA)

- Antes de enviar texto al modelo hay que **quitar números de línea, nombres y cualquier dato del
  cliente**, y mandar solo el texto de la observación.
- Hay que validar con InnovacionTeams que la política interna permite usar un proveedor externo
  de IA y bajo qué condiciones (retención de datos, región).
- La clave de la API va en variables de entorno de Render, nunca en el código.
- **Costo:** se paga por uso. Clasificar solo las observaciones nuevas y guardar el resultado
  mantiene el costo bajo; conviene estimarlo con un mes real antes de activarlo.

---

## 3. Otras automatizaciones

| Idea | Qué aporta | Notas |
|---|---|---|
| **Historial de pendientes en SharePoint** | La curva «Evolución de pendientes» deja de perderse cuando Render se duerme | Una medición cada 10 min en una lista de SharePoint. Esfuerzo bajo |
| **Alertas a Microsoft Teams** | Aviso si el RPA lleva X min sin procesar en horario laboral, si suben las observadas o si hay pendientes muy antiguas | Webhook de Teams o Graph. Necesita un disparador externo (GitHub Actions) por el plan gratuito |
| **Corrección masiva de «mal cargadas» (Lista 1)** | Arreglar en bloque las gestiones con campos del flujo incorrectos | Con vista previa y bitácora, igual que la carga masiva |
| **Botón «devolver a la cola»** | Reenviar al RPA una gestión observada | Escribe en SharePoint: requiere bitácora de quién lo hizo |
| **Antigüedad de pendientes** | Cuántos días lleva cada pendiente y separación por rangos (menos de 1 día, 1–7, más de 7) | Ayuda a priorizar |

## 4. Integraciones con otros servicios

- **Plataforma del RPA.** UiPath Orchestrator, Power Automate y Automation Anywhere suelen tener
  una API para ver procesos, colas y errores, y a veces para lanzar ejecuciones.
  **Falta saber qué herramienta se usa.**
- **OTRS.** Ver el estado del ticket asociado a cada gestión desde Diagnóstico, si la instancia
  tiene habilitado el *GenericInterface* REST.
- **Sistemas de la operadora.** Solo con acceso de lectura autorizado por TI y credenciales en
  variables de entorno.

## 5. Observaciones pendientes

- **Login.** El logo de la pantalla de inicio aparece como un círculo vacío y los campos se ven
  angostos. Ya pasaba antes del cambio de paleta; se revisará cuando se trabaje el login.
- **Reloj del RPA.** La «última ejecución RPA» marcó una hora posterior a la actual. Conviene
  revisar si el reloj de la máquina del RPA está adelantado.
