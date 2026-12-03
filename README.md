# MicO

Plataforma de delivery con tres roles (cliente, empresa, repartidor), mapas y seguimiento
de pedidos. Stack: **Django + DRF** (API) y **React + TypeScript** (web).

> **Estado:** refactor en curso. El código nuevo vive en `server/` y `web/`. El código
> anterior (`Backend/` y `Frontend/`) se conserva como referencia hasta terminar la
> migración y luego se elimina. Avance: Fase 0 (infraestructura y tooling), Fase 1
> (dominio del backend), Fase 2 (API HTTP segura), Fase 3 (tiempo real e integraciones) y
> Fase 4 (diseño y base del frontend) completadas; en curso la Fase 5 (funciones de cada
> sección): ya están la compra del cliente y los paneles de comercio y repartidor.

## Contenido

1. [Estructura](#estructura)
2. [Inicio rápido](#inicio-rápido)
3. [Guía de Docker Compose](#guía-de-docker-compose-postgres--postgis--redis)
4. [Backend: modelo de dominio](#backend-modelo-de-dominio-fase-1)
5. [API HTTP](#api-http-fase-2)
6. [Tiempo real, tareas, rutas y pagos](#tiempo-real-tareas-rutas-y-pagos-fase-3)
7. [Web: diseño, navegación y datos](#web-diseño-navegación-y-datos-fase-4)
8. [Mapas](#mapas)
9. [Calidad automática y CI](#calidad-automática-y-ci)
10. [Reporte de tecnologías](#reporte-de-tecnologías-de-mico)

## Estructura

```
server/   API nueva: Django 6 + DRF + PostGIS + Redis        (uv, ruff, mypy, pytest)
web/      Frontend nuevo: React 19 + TypeScript + Tailwind 4 (Vite, ESLint, Vitest)
Backend/  (legacy) API anterior
Frontend/ (legacy) Frontend anterior
```

## Inicio rápido

Requisitos: Git y Docker (Compose v2). Nada más.

```bash
git clone <url-del-repositorio>
cd MicO
cp .env.example .env            # en Windows (PowerShell): Copy-Item .env.example .env
# edita .env: cambia POSTGRES_PASSWORD y SECRET_KEY (ver más abajo)
docker compose up -d --build
curl http://localhost:8000/api/v1/health/
```

Si recibes el `.env` ya configurado de otra persona del equipo, cópialo en la raíz del repo
y sáltate la edición.

Web en http://localhost:5173 · API docs en http://localhost:8000/api/docs/

## Guía de Docker Compose (Postgres + PostGIS + Redis)

Esta guía levanta todo el entorno de desarrollo de MicO con un solo comando. No necesitas
instalar Python, Node, PostgreSQL, PostGIS, GDAL ni Redis en tu máquina.

### 1. Requisitos

| Herramienta                     | Versión mínima | Para qué                                        |
| ------------------------------- | -------------- | ----------------------------------------------- |
| Docker Desktop (o Docker + Compose v2) | 27+     | Ejecutar los contenedores                       |
| Git                             | 2.40+          | Clonar el repo                                  |
| uv _(opcional)_                 | 0.10+          | Ejecutar tooling del servidor fuera de Docker   |
| Node 24 _(opcional)_            | 22+            | Ejecutar tooling del frontend fuera de Docker   |

En Windows, Docker Desktop debe usar el backend **WSL 2** (es el valor por defecto).

### 2. Primer arranque (5 pasos)

```bash
# 1) Variables de entorno
cp .env.example .env
#    Edita .env: cambia POSTGRES_PASSWORD y SECRET_KEY (mínimo 32 caracteres: firma los JWT).
#    Genera una SECRET_KEY con:
#    python -c "import secrets; print(secrets.token_urlsafe(50))"

# 2) Construir las imágenes y levantar todo
docker compose up -d --build

# 3) Verificar que los 6 servicios estén arriba
docker compose ps

# 4) Comprobar la API (debe mostrar postgis, database y redis en "ok")
curl http://localhost:8000/api/v1/health/

# 5) Crear tu superusuario para /admin (a partir de la Fase 1)
docker compose exec server python manage.py createsuperuser
```

Direcciones disponibles:

| Servicio        | URL                              |
| --------------- | -------------------------------- |
| Web (Vite)      | http://localhost:5173            |
| API             | http://localhost:8000/api/v1/    |
| Swagger / docs  | http://localhost:8000/api/docs/ (solo en desarrollo) |
| Admin de Django | http://localhost:8000/admin/     |
| PostgreSQL      | `localhost:5432` (usuario/clave de `.env`) |
| Redis           | `localhost:6379`                 |

### 3. Qué hace cada servicio

| Servicio | Imagen                       | Función                                                             |
| -------- | ---------------------------- | ------------------------------------------------------------------- |
| `db`     | `postgis/postgis:17-3.5`     | PostgreSQL 17 con la extensión PostGIS 3.5 (consultas geoespaciales) |
| `redis`  | `redis:7-alpine`             | Caché, sesiones revocadas, canales WebSocket y cola de Celery       |
| `server` | build de `server/Dockerfile` | Django (con GDAL/GEOS/PROJ instalados). Aplica migraciones al iniciar |
| `worker` | la imagen de `server`        | Celery: envía correos y ejecuta las tareas                          |
| `beat`   | la imagen de `server`        | Celery beat: lanza las tareas programadas                           |
| `web`    | `node:24-alpine`             | Servidor de desarrollo de Vite con recarga en caliente              |

Los datos persisten en volúmenes con nombre (`pgdata`, `redisdata`), así que sobreviven a
`docker compose down`. Solo se borran con `docker compose down -v`.

### 4. Modos de trabajo

**A. Todo en Docker** (recomendado en Windows, porque GeoDjango necesita GDAL):

```bash
docker compose up -d --build
docker compose logs -f server        # ver logs
docker compose logs -f worker        # correos y tareas
docker compose restart worker beat   # tras cambiar código de tareas (no recargan solos)
```

**B. Solo infraestructura en Docker, código en tu máquina:**

```bash
docker compose up -d db redis
cd server && uv sync && uv run python manage.py runserver   # requiere GDAL local
cd server && uv run celery -A config worker --loglevel=info  # en Windows añade --pool=solo
cd server && uv run celery -A config beat --loglevel=info
cd web && npm install && npm run dev        # Node 24 (mínimo 22)
```

> Para el modo B define `DJANGO_SETTINGS_MODULE=config.settings.dev` en `.env`.
>
> En Windows, GeoDjango necesita las librerías GDAL/GEOS instaladas localmente (OSGeo4W).
> Por eso en Windows se recomienda el modo A y ejecutar los comandos del servidor con
> `docker compose exec server ...`. El frontend sí funciona sin problema fuera de Docker.

### 5. Comandos del día a día

```bash
# Servidor (dentro del contenedor)
docker compose exec server python manage.py makemigrations
docker compose exec server python manage.py migrate
docker compose exec server pytest                 # tests (exige cobertura mínima del 80%)
docker compose exec server ruff check .           # lint
docker compose exec server ruff format .          # formato
docker compose exec server mypy                   # tipos (modo estricto, apps/ y config/)

# Web (fuera de Docker)
cd web
npm install
npm run api:generate                              # cliente de la API (ver sección Web)
npm run lint && npm run typecheck && npm test && npm run build

# Base de datos
docker compose exec db psql -U mico -d mico       # consola SQL
docker compose exec db psql -U mico -d mico -c "SELECT postgis_version();"

# Ciclo de vida
docker compose stop                               # pausar
docker compose down                               # apagar (conserva datos)
docker compose down -v                            # apagar y BORRAR datos
docker compose build --no-cache server            # reconstruir desde cero
```

### 6. Calidad automática (pre-commit y CI)

```bash
cd server
uv sync
uv run pre-commit install        # activa los hooks en .git/hooks (una sola vez)
uv run pre-commit run --all-files
```

Cada `git commit` ejecuta: limpieza de espacios y finales de línea, detección de claves
privadas y secretos (gitleaks), ruff (lint + formato) y ESLint/Prettier del frontend.
En GitHub, `.github/workflows/ci.yml` repite todo en cada push a `main` y en cada PR, e
incluye mypy, la validación del esquema OpenAPI (y que `web/openapi.yaml` esté al día), pytest (contra un PostGIS y un Redis
reales) y el build del frontend.

### 7. Solución de problemas

| Síntoma                                              | Causa y solución                                                                 |
| ---------------------------------------------------- | -------------------------------------------------------------------------------- |
| `failed to connect to the docker API`                | Docker Desktop no está corriendo. Ábrelo y espera a que diga "Engine running".   |
| `POSTGRES_PASSWORD ... Define en .env`               | Falta el archivo `.env`. Ejecuta `cp .env.example .env`.                         |
| `port is already allocated` (5432, 6379, 8000, 5173) | Otro proceso usa el puerto. Detenlo o cambia el puerto izquierdo en el compose.  |
| `/api/v1/health/` devuelve 503 con `redis: error`    | Redis aún arranca; revisa `docker compose ps` y reintenta.                       |
| Cambié la clave de Postgres y ya no conecta          | El volumen conserva la clave vieja. Usa `docker compose down -v` (borra datos).  |
| `OSError: GDAL library not found` fuera de Docker    | Ejecuta los comandos del servidor dentro del contenedor (modo A).                |
| Cambios del frontend no aparecen (Windows)           | Reinicia `web`: `docker compose restart web`.                                    |
| La web no encuentra un paquete tras `git pull`       | `docker compose restart web` vuelve a instalar las dependencias.                 |
| El editor no encuentra `@/api/generated/...`         | Falta generar el cliente: `cd web && npm run api:generate`.                      |

### 8. Hacia producción (Fase 7)

El `docker-compose.yml` actual es **solo para desarrollo** (código montado como volumen,
`runserver`, puertos expuestos). Para producción se usará el mismo `server/Dockerfile`
con `config.settings.prod` y Daphne (HTTP y WebSockets), Postgres y Redis gestionados, y la web compilada
(`npm run build`) servida como estáticos.

## Backend: modelo de dominio (Fase 1)

El backend se organiza en una app de Django por dominio. Los identificadores del código
están en inglés y los textos visibles para el usuario en español.

| App         | Responsabilidad                                                                 |
| ----------- | ------------------------------------------------------------------------------- |
| `common`    | Excepciones de dominio, utilidades geográficas, modelo base con fechas, `seed_demo` |
| `accounts`  | Usuario (login por correo, roles) y perfil de repartidor                        |
| `merchants` | Comercios: slug, ubicación PostGIS, radio de entrega, horarios, aprobación      |
| `catalog`   | Categorías, productos, grupos de opciones y opciones (extras)                   |
| `addresses` | Direcciones del usuario con ubicación y una predeterminada                      |
| `cart`      | Carrito único por usuario (puede mezclar comercios)                             |
| `orders`    | Compra (`Checkout`), pedidos, ítems, historial y máquina de estados             |
| `delivery`  | Ubicación de repartidores, disponibilidad y asignación de pedidos               |

Convención de capas dentro de cada app:

- `models.py`: datos y restricciones de integridad (también a nivel de base de datos).
- `services.py`: **toda la escritura**. Cada caso de uso es una función con argumentos
  nombrados que corre en una transacción y valida las reglas de negocio.
- `selectors.py`: consultas de lectura (incluidas las geoespaciales).
- Los servicios lanzan excepciones de `apps/common/exceptions.py`
  (`ValidationFailed`, `Forbidden`, `NotFound`, `Conflict`, `InvalidTransition`). La capa
  HTTP las traduce a 400, 403, 404 y 409.
- `serializers.py`, `views.py` y `urls.py`: la capa HTTP (ver [API HTTP](#api-http-fase-2)).

### Ciclo de vida de un pedido

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> accepted: comercio
    pending --> cancelled: cliente / comercio
    accepted --> preparing: comercio
    accepted --> cancelled: comercio
    preparing --> ready: comercio
    preparing --> cancelled: comercio
    ready --> on_the_way: repartidor asignado
    ready --> cancelled: comercio
    on_the_way --> delivered: repartidor asignado
    delivered --> [*]
    cancelled --> [*]
```

Las transiciones válidas viven en `apps/orders/states.py`. Además del rol, el servicio
comprueba que el actor sea parte del pedido (el cliente que lo hizo, el dueño del comercio
o el repartidor asignado); el rol `admin` puede ejecutar cualquier transición válida. Cada
cambio queda en el historial (`OrderStatusChange`).

### Reglas de negocio garantizadas por el servidor

- **Precios:** `place_order` recalcula precios y totales desde la base de datos; el cliente
  nunca los envía. Cada pedido guarda una copia de nombre, precio y dirección, así que
  cambios posteriores del catálogo no lo alteran.
- **Compra multi-comercio:** un `Checkout` agrupa un pedido por comercio, todo en una
  transacción. Si un comercio no puede atender, no se crea nada y el carrito queda intacto.
- **Cobertura:** el comercio debe estar aprobado, abierto y dentro de su horario, y la
  dirección dentro de su radio de entrega (distancia calculada con PostGIS).
- **Asignación de repartidor:** `assign_courier` bloquea la fila del pedido
  (`SELECT ... FOR UPDATE`); si dos repartidores lo intentan a la vez, el segundo recibe un
  conflicto. Solo se asignan pedidos en estado «listo» a repartidores aprobados y disponibles.
- **Integridad en base de datos:** restricciones `CHECK` (importes no negativos,
  `total = subtotal + envío`), una dirección predeterminada por usuario y correo único sin
  distinguir mayúsculas.

### Datos de demostración

```bash
docker compose exec server python manage.py seed_demo
```

Crea 5 cuentas (`admin@`, `cliente@`, `pizzeria@`, `burger@` y `repartidor@mico.test`),
dos comercios con menú y extras, y una dirección para el cliente. La contraseña de todas es
`mico-demo-123` (o la que indiques con `--password`). Es idempotente y **solo funciona con
`DEBUG=True`**. El panel de administración está en http://localhost:8000/admin/.

### Migraciones y base de datos local

Las migraciones están versionadas en cada app (`apps/*/migrations/`). Tras cambiar un modelo:

```bash
docker compose exec server python manage.py makemigrations
docker compose exec server python manage.py migrate
```

Si alguien tiene una base local creada antes de la Fase 1, debe recrearla, porque cambió el
modelo de usuario (`AUTH_USER_MODEL`) y Django no permite migrar ese cambio sobre datos
existentes:

```bash
docker compose stop server
docker compose exec db sh -c 'dropdb -U $POSTGRES_USER --force $POSTGRES_DB && createdb -U $POSTGRES_USER $POSTGRES_DB'
docker compose up -d server
```

### Configuración de producción

`config.settings.prod` exige `ALLOWED_HOSTS` y activa HTTPS obligatorio, HSTS, cookies
seguras y Content Security Policy (nativa de Django). Variables adicionales:

| Variable            | Por defecto | Efecto                                                              |
| ------------------- | ----------- | ------------------------------------------------------------------- |
| `ALLOWED_HOSTS`     | (obligatoria) | Lista de dominios permitidos, separados por comas                 |
| `API_DOCS_ENABLED`  | `False`     | Publica Swagger y el esquema OpenAPI (en desarrollo siempre están activos) |
| `CSP_REPORT_ONLY`   | `False`     | Solo reporta violaciones de la CSP sin bloquearlas (para pruebas)   |
| `SECURE_SSL_REDIRECT` | `True`    | Redirige HTTP a HTTPS                                               |
| `NUM_PROXIES`       | `0`         | Proxies delante de la app; sin esto el límite de intentos vería la IP del proxy |
| `SENTRY_DSN`        | (vacío)     | Activa el reporte de errores a Sentry                               |
| `EMAIL_URL`         | `consolemail://` | Servidor SMTP; con el valor por defecto **no se envía ningún correo** |
| `FRONTEND_URL`      | `http://localhost:5173` | Dominio de la web en los enlaces de los correos |

Verificación de la configuración de producción:

```bash
docker compose run --rm -e ALLOWED_HOSTS=api.ejemplo.com -e SECRET_KEY=<clave-larga-aleatoria> \
  -e EMAIL_URL=smtp+tls://usuario:clave@smtp.ejemplo.com:587 \
  server python manage.py check --deploy --settings=config.settings.prod
```

## API HTTP (Fase 2)

Base: `http://localhost:8000/api/v1/`. La referencia completa y probable de cada endpoint
(campos, filtros y respuestas) está en Swagger: http://localhost:8000/api/docs/ (esquema en
`/api/schema/`). En Swagger, pega el `access` que devuelve el login en **Authorize**.

### Probar la API

Con el stack arriba y los [datos de demostración](#datos-de-demostración) cargados
(las cuentas de demostración ya están confirmadas; en Windows PowerShell usa `curl.exe`, o
hazlo desde Swagger):

```bash
curl -c cookies.txt -H "Content-Type: application/json" \
  -d '{"email":"cliente@mico.test","password":"mico-demo-123"}' \
  http://localhost:8000/api/v1/auth/login/          # devuelve "access" y guarda la cookie
curl -H "Authorization: Bearer <access>" http://localhost:8000/api/v1/orders/
curl -b cookies.txt -c cookies.txt -X POST http://localhost:8000/api/v1/auth/refresh/
curl -b cookies.txt -X POST http://localhost:8000/api/v1/auth/logout/
```

`cookies.txt` contiene una sesión: bórralo al terminar.

### Endpoints

| Quién | Rutas | Para qué |
| --- | --- | --- |
| Público | `GET health/` | Estado del servicio |
| Público | `GET merchants/`, `merchants/{slug}/`, `merchants/{slug}/products/` | Comercios aprobados y su menú. `?search=`, `?lat=&lng=` (solo los que entregan ahí) |
| Público | `GET products/` | Búsqueda de productos: `?search=`, `merchant`, `category`, `ordering` |
| Público | `POST auth/register/`, `verify-email/` | Registro y confirmación del correo |
| Público | `POST auth/login/`, `refresh/`, `logout/` | Sesión |
| Autenticado | `GET, PATCH auth/me/` | Perfil propio (nombre, teléfono, foto) |
| Cliente | `addresses/` (CRUD) y `addresses/{id}/set-default/` | Direcciones |
| Cliente | `cart/`, `cart/items/`, `cart/items/{id}/` | Carrito |
| Cliente | `POST checkout/` | Convierte el carrito en pedidos |
| Según rol | `GET orders/`, `orders/{id}/` | Pedidos propios. `?status=`, `active`, `merchant` |
| Según rol | `GET orders/{id}/route/`, `courier-location/` | Ruta y posición de un pedido en curso |
| Autenticado | `POST realtime/ticket/` | Ticket para abrir el WebSocket |
| Cliente | `GET payments/{checkout}/`, `POST payments/{checkout}/simulate/` | Estado del pago y pago simulado |
| Según rol | `POST orders/{id}/accept/`, `prepare/`, `ready/`, `pick-up/`, `deliver/`, `cancel/` | Cambios de estado (con `note` opcional) |
| Comercio | `merchant/stores/` (crear, ver, editar) y `PUT merchant/stores/{id}/hours/` | Sus comercios y horarios |
| Comercio | `merchant/categories/`, `products/`, `option-groups/`, `options/` | Su catálogo (CRUD) |
| Repartidor | `courier/profile/` | Perfil y estado de aprobación |
| Repartidor aprobado | `courier/availability/`, `location/`, `available-orders/`, `orders/{id}/claim/` | Reparto |

No existe `PATCH` sobre un pedido: su estado solo cambia con las acciones. Cada pedido
incluye `allowed_actions` con las que el usuario actual puede ejecutar.

### Convenciones

- **Coordenadas:** `{"latitude": 8.98, "longitude": -79.52}`.
- **Paginación:** `?page=` y `?page_size=` (20 por defecto, máximo 100); la respuesta trae
  `count`, `next`, `previous` y `results`.
- **Imágenes:** `multipart/form-data`; JPG, PNG o WebP de hasta 2 MB.
- **Errores:** [RFC 7807](https://www.rfc-editor.org/rfc/rfc7807)
  (`application/problem+json`). Nunca incluyen trazas ni mensajes internos.

```json
{"type": "about:blank", "title": "Bad Request", "status": 400,
 "detail": "Los datos enviados no son válidos.", "code": "validation_failed",
 "errors": {"email": ["Ya existe una cuenta con este correo."]}}
```

### Sesiones y seguridad

- **Access token** (JWT, 15 min): llega en el cuerpo; la web lo guardará solo en memoria y
  lo envía como `Authorization: Bearer <token>`.
- **Refresh token** (7 días): solo en la cookie `mico_refresh` (`HttpOnly`, `SameSite=Lax`,
  limitada a `/api/v1/auth/` y `Secure` fuera de desarrollo). `refresh/` entrega uno nuevo e
  invalida el anterior.
- **Cierre de sesión inmediato:** los tokens de una sesión comparten un identificador (`sid`).
  `logout/` invalida el refresh y anota el `sid` en Redis, así que sus access tokens dejan de
  valer al instante; las sesiones de otros dispositivos siguen abiertas. Si Redis no responde,
  las peticiones autenticadas fallan en vez de aceptarse.
- Los endpoints de sesión rechazan peticiones con un `Origin` que no esté en
  `CORS_ALLOWED_ORIGINS` (ni sea la propia API).
- **Límite de intentos por IP:** login y login del panel `/admin/` 5/min, registro 10/hora,
  confirmación de correo 10/min y refresh 30/min (responde 429 con `Retry-After`).
- **Permisos:** autenticación obligatoria por defecto; cada área exige su rol y cada consulta
  se filtra por propietario, así que un recurso ajeno responde 404.
- **Privacidad:** antes de tomar un pedido el repartidor no ve datos del cliente, y ningún
  endpoint expone las ubicaciones de los repartidores.

Los tokens vencidos y los registros sin confirmar se limpian a diario con una tarea
[programada](#tareas-en-segundo-plano).

### Alta de comercios y repartidores

`register/` responde siempre lo mismo (202), exista o no el correo, para no revelar quién
tiene cuenta. Si el correo es nuevo, la cuenta queda sin confirmar y se envía un enlace; si
ya existe, su dueño recibe un aviso y nada cambia. `verify-email/` pide `uid`, `token` y la
contraseña elegida, activa la cuenta y abre la sesión. El enlace caduca a los 3 días y es de
un solo uso; registrarse de nuevo con un correo sin confirmar reemplaza el registro anterior.
Hasta confirmarla, el login responde igual que con una clave errónea.

En desarrollo (`EMAIL_URL=consolemail://`) el correo se imprime en
`docker compose logs worker`. Allí el enlace sale codificado para correo (`=3D`, líneas
cortadas), así que no lo copies: usa las líneas `uid:` y `token:` y abre
`http://localhost:5173/verificar-correo?uid=<uid>&token=<token>`.

El registro público admite los roles `customer`, `merchant` y `courier` (nunca `admin`).
Un repartidor queda **pendiente de aprobación**; un comerciante crea su comercio, que también
queda pendiente. Mientras tanto el comercio puede preparar su menú, pero no aparece en el
catálogo ni recibe pedidos, y el repartidor solo puede ver su perfil. Un administrador
aprueba desde http://localhost:8000/admin/ con la acción «Aprobar ... seleccionados».

### Logs y errores

Cada petición se registra con structlog: método, ruta (sin parámetros), estado, duración, id
de usuario y `request_id`, que también vuelve en la cabecera `X-Request-ID`. En desarrollo
salen legibles y con `LOG_JSON=True` (o `DEBUG=False`) en JSON. Sentry solo se activa si se
define `SENTRY_DSN`, y se configura para no enviar datos del usuario, cuerpos, cookies,
parámetros de URL ni variables locales.

Variables (todas opcionales, con su valor por defecto en `.env.example`):

| Variable | Efecto |
| --- | --- |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS` | Duración de los tokens |
| `REFRESH_COOKIE_SAMESITE` | `SameSite` de la cookie de sesión |
| `THROTTLE_LOGIN`, `THROTTLE_REGISTER`, `THROTTLE_REFRESH`, `THROTTLE_VERIFY`, `THROTTLE_ADMIN_LOGIN` | Límites, formato `5/min`, `10/hour` |
| `EMAIL_URL`, `DEFAULT_FROM_EMAIL` | Servidor de correo y remitente |
| `FRONTEND_URL` | URL de la web usada en los enlaces de los correos |
| `NUM_PROXIES` | Proxies de confianza delante de la app |
| `LOG_LEVEL`, `LOG_JSON` | Nivel y formato de los logs |
| `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE` | Reporte de errores y trazas |

## Tiempo real, tareas, rutas y pagos (Fase 3)

### WebSocket

1. Pide un ticket con tu access token: `POST /api/v1/realtime/ticket/`.
2. Antes de 30 segundos abre `ws://localhost:8000/ws/events/?ticket=<ticket>`.

El ticket sirve una sola vez (el access token nunca va en la URL), y solo se aceptan
conexiones cuyo `Origin` esté en `CORS_ALLOWED_ORIGINS`. El servidor decide qué recibe cada
usuario; no hay suscripciones que pedir:

| Evento | Quién lo recibe | Datos |
| --- | --- | --- |
| `order.updated` | Cliente, comercio y repartidor asignado | `order_id`, `status` |
| `order.available` | Repartidores disponibles cerca de un pedido listo | `order_id` |
| `courier.location` | El comercio mientras el repartidor va a recoger; el cliente cuando va en camino | `order_id`, `location`, `at` |

Los eventos solo avisan: los datos completos se vuelven a pedir a la API. El repartidor envía
su posición por el mismo socket (como máximo una cada 2 s) o con `PUT courier/location/`:

```json
{"type": "location.update", "latitude": 8.98, "longitude": -79.52}
```

Tras cerrar sesión el socket deja de entregar eventos y se cierra con el código `4401`, el
mismo que se usa si el ticket no es válido. Para probarlo desde la consola del navegador en
http://localhost:5173:

```js
const api = "http://localhost:8000/api/v1";
const post = (path, body, token) =>
  fetch(api + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
    body: JSON.stringify(body),
  }).then((r) => r.json());
const { access } = await post("/auth/login/", { email: "cliente@mico.test", password: "mico-demo-123" });
const { ticket } = await post("/realtime/ticket/", {}, access);
new WebSocket(`ws://localhost:8000/ws/events/?ticket=${ticket}`).onmessage = (e) => alert(e.data);
```

### Tareas en segundo plano

| Tarea | Cuándo | Qué hace |
| --- | --- | --- |
| `send_email` | Al registrarse | Envía el correo (reintenta si el SMTP falla) |
| `expire_pending_orders` | Cada minuto | Cancela pedidos sin aceptar tras `ORDER_PENDING_TIMEOUT_MINUTES` (15) |
| `cleanup_accounts` | Cada día | Borra tokens vencidos y registros sin confirmar de más de 3 días |

Debe haber **un solo** proceso `beat`; los `worker` pueden ser varios.

### Rutas

`orders/{id}/route/` devuelve distancia, duración y la línea en orden `[longitud, latitud]`.
Los extremos los fija el servidor según el estado del pedido, así que no es un proxy abierto.
`ROUTING_URL` apunta a un servicio compatible con la API de [OSRM](https://project-osrm.org/)
(propio o contratado; no uses el servidor de demostración público en producción). A ese
servicio solo viajan coordenadas y la respuesta se guarda 60 s. Si la variable está vacía o el
servicio falla, se responde una línea recta con `"estimated": true`.

### Pagos

Cada compra tiene un `Payment` (`apps/payments`), que nunca guarda datos de tarjetas.

- **Efectivo:** queda pendiente y se marca como pagado cuando se entregan sus pedidos.
- **Tarjeta y Yappy:** **todavía no hay pasarela real.** Con `PAYMENTS_SIMULATED=True` (solo
  desarrollo; producción lo ignora) se usa un proveedor simulado y el cliente decide el
  resultado con `POST payments/{checkout}/simulate/` y `{"succeeded": true}`. Sin la
  simulación, el checkout rechaza esos métodos.
- El comercio no puede aceptar un pedido en línea sin pago confirmado. Un pago rechazado
  cancela los pedidos, y cancelar un pedido ya pagado reembolsa su parte.

Una pasarela real se añade implementando `PaymentProvider` en `apps/payments/providers.py`,
junto con su webhook firmado.

## Web: diseño, navegación y datos (Fase 4)

Con el stack arriba y los [datos de demostración](#datos-de-demostración) cargados, entra en
http://localhost:5173 con una de esas cuentas.

### Pantallas

| Ruta | Quién | Contenido |
| --- | --- | --- |
| `/` | Todos | Redirige al login o al inicio del rol |
| `/login`, `/registro` | Sin sesión | Acceso y alta (cliente, comercio o repartidor) |
| `/verificar-correo` | Enlace del correo | Confirma la cuenta y abre la sesión |
| `/cliente` | Cliente | Portada: pedido en curso, platos destacados, comercios con búsqueda, filtros y orden |
| `/cliente/comercios/{slug}` | Cliente | Menú por categorías; extras, notas y cantidad de cada plato |
| `/cliente/carrito` | Cliente | Cantidades, dirección, forma de pago y confirmación |
| `/cliente/pedidos/{id}` | Cliente | Seguimiento por pasos, detalle, cancelación y pago de prueba |
| `/comercio` | Comercio | Abrir o pausar sus locales y tablero de pedidos en curso (aceptar, preparar, listo, cancelar) |
| `/repartidor` | Repartidor | Conectarse, ver pedidos cercanos, tomarlos, marcar recogida y entrega |
| `/{rol}/pedidos`, `/{rol}/perfil` | Cada rol | Lista de pedidos; datos y cierre de sesión |

Las cuentas `admin` solo ven un aviso: se administran en `/admin/` del servidor.

La portada solo muestra datos que existen en la API. La distancia es en línea recta desde la
dirección principal (la cobertura la decide el servidor) y los platos o comercios sin foto
usan una ilustración elegida por su nombre (`web/src/lib/food.ts`). Los platos destacados y
precios «desde» salen de los primeros 100 productos, y los filtros actúan sobre la página de
comercios visible. El seguimiento consulta el pedido cada 10 s; los avisos por WebSocket aún
no están conectados en la web. La primera dirección se crea desde el carrito con la ubicación
del navegador.

Los paneles consultan los pedidos cada 10 s. Mientras el repartidor está conectado, la web
envía su ubicación cada 30 s; «Ver en el mapa» abre OpenStreetMap en otra pestaña.

### Probar el ciclo de un pedido

Usa una ventana (o perfil) del navegador por cuenta, porque comparten la cookie de sesión.

1. `cliente@mico.test`: agrega un plato y confirma el pedido en efectivo.
2. `pizzeria@mico.test` o `burger@mico.test`: acepta, prepara y marca listo.
3. `repartidor@mico.test`: conéctate, toma el pedido, marca recogida y entrega.

Los pedidos solo se ofrecen cerca del repartidor. Si no estás en Ciudad de Panamá, simula la
ubicación `8.977, -79.529` en las herramientas del navegador (en Chrome y Edge, panel
*Sensors*).

Pendiente de la Fase 5: gestión del menú, mapas dentro de la web, tiempo real, edición de
perfil y direcciones, recuperación de contraseña, reseñas, cupones y ventas del comercio.

### Organización de `web/src`

```
api/          cliente HTTP (http.ts), errores y código generado (generated/, no versionado)
session/      estado de sesión y su recuperación o cierre
assets/       imágenes
routes/       mapa de rutas, guardas por rol y páginas de error
components/   estructura común (AppShell), portada, logo y componentes base (ui/)
lib/          formato, distancias y horarios
features/     pantallas por área: auth, customer, cart, merchant, courier, orders, profile
```

### Diseño

Los *tokens* (colores, radios, sombra, tipografía Inter) viven en `web/src/index.css`; los
componentes usan esos nombres, nunca colores sueltos. Tema claro y cálido, navegación inferior
en móvil y superior en pantallas grandes. La foto de portada es
`web/src/assets/hero.avif` y se muestra con `components/Hero.tsx`; el logo es `components/Logo.tsx`. Los componentes base siguen el patrón de shadcn/ui
(código propio del proyecto, con `class-variance-authority` y `tailwind-merge`).

### Contrato con la API

`web/openapi.yaml` es el esquema de la API y se versiona. Orval genera a partir de él
`web/src/api/generated/`, que no se versiona: los comandos `dev`, `build`, `lint`,
`typecheck` y `test` lo regeneran solos. Tras cambiar la API, actualiza el esquema desde la
raíz del repo (el CI falla si queda desfasado):

```bash
docker compose exec -T server python manage.py spectacular --validate --fail-on-warn --file openapi.tmp.yaml
mv server/openapi.tmp.yaml web/openapi.yaml   # en PowerShell: Move-Item -Force
```

### Sesión en el navegador

- El access token vive solo en memoria; el refresh token es una cookie `HttpOnly` que el
  código no puede leer. Al recargar, la sesión se recupera con `auth/refresh/`.
- Cuando el access token vence se renueva una sola vez aunque haya varias peticiones o
  pestañas (el refresh token rota en cada uso) y la petición se repite.
- Al cambiar de usuario se vacía la caché de datos.
- Las guardas de rutas solo ordenan la navegación: los permisos los impone el servidor.

La URL de la API se configura con `VITE_API_URL` (`.env.example`).

## Mapas

El mapa usa **MapLibre GL** con el estilo vectorial de **OpenFreeMap** (datos de
OpenStreetMap). No requiere API key. La atribución a OpenStreetMap es obligatoria.

## Calidad automática y CI

Los hooks y el CI se explican en la sección 6 de la guía de Docker (pre-commit y CI).

## Reporte de tecnologías de MicO

Para cada herramienta se responde lo mismo:

- **Qué es:** definición.
- **Función en el desarrollo de software:** para qué existe en general.
- **Aporte real a MicO:** qué problema concreto del proyecto resuelve.
- **Rol en el proyecto:** dónde vive y cómo se usa.
- **Reemplaza a:** lo que había antes (o la ausencia de ello).

Estado: ✅ instalada y verificada · ⏳ prevista en la fase indicada.

---

### Resumen de decisiones y desviaciones del plan

| Tema | Plan original | Implementado | Motivo |
| --- | --- | --- | --- |
| Carpetas nuevas | `backend/` y `web/` | `server/` y `web/` | En Windows y macOS el sistema de archivos no distingue mayúsculas: `backend/` habría chocado con el `Backend/` existente. |
| Django | 6.x | 6.1.3 | Última versión estable. |
| Vite | 7 | 8.4 | La plantilla oficial ya usa la 8. Es compatible con todo el resto. |
| TypeScript | última | 6.0 (no 7) | `typescript-eslint` aún no soporta TS 7. Se migrará cuando lo soporte. |
| ESLint | última | 9 (no 10) | `eslint-plugin-jsx-a11y` (accesibilidad) solo soporta hasta ESLint 9. |
| Mapa | MapTiler | OpenFreeMap + MapLibre | Gratis, sin API key, datos de OpenStreetMap. |
| Linter del template | — | oxlint descartado | Se mantiene ESLint por sus plugins de accesibilidad y reglas de tipos. |

---

### A. Backend

#### Python 3.13 ✅
- **Qué es:** lenguaje de programación interpretado, de tipado dinámico y muy legible.
- **Función general:** lenguaje de propósito general; en la web se usa para APIs, automatización y datos.
- **Aporte a MicO:** 3.13 trae mejoras de rendimiento y mensajes de error más claros, y soporte de tipado moderno (`list[str]`, `X | None`) que hace posible el modo estricto de mypy.
- **Rol:** lenguaje de todo `server/`.
- **Reemplaza a:** Python 3.12 sin tipado estricto del código anterior.

#### Django 6.1 ✅
- **Qué es:** framework web de alto nivel "con baterías incluidas": ORM, migraciones, autenticación, panel de administración, protecciones de seguridad.
- **Función general:** acelera el desarrollo de aplicaciones web con una estructura estándar y segura por defecto.
- **Aporte a MicO:** mantiene el stack que pediste. Django 6 incorpora Content Security Policy nativa, mejor soporte async (necesario para WebSockets) y un ORM maduro con soporte geoespacial (GeoDjango). El admin servirá para aprobar empresas y repartidores sin construir un panel propio.
- **Rol:** núcleo del backend. Settings por entorno (`dev`, `test`, `prod`), ORM, migraciones y admin.
- **Reemplaza a:** Django 5.2 con un único `settings.py` sin separación de entornos, `ALLOWED_HOSTS` vacío y sin cabeceras de seguridad.

#### Django REST Framework (DRF) ✅
- **Qué es:** librería para construir APIs REST sobre Django: serializadores, vistas, permisos, paginación, throttling.
- **Función general:** estandariza cómo se exponen y validan los datos de una API.
- **Aporte a MicO:** centraliza validación y permisos. En el código anterior, un cliente podía enviar `estado` o `repartidor_id` en su pedido porque no había una frontera clara entre datos de entrada y reglas de negocio. DRF obliga a declarar qué campos entran y qué usuario puede hacer qué.
- **Rol:** capa HTTP de todas las apps (`/api/v1/...`). Paginación por defecto de 20 elementos y autenticación obligatoria salvo endpoints públicos explícitos.
- **Reemplaza a:** DRF 3.16 usado con `ModelViewSet` abiertos y lógica de negocio dentro de las vistas.

#### drf-spectacular ✅
- **Qué es:** generador de esquemas OpenAPI 3 para DRF; sirve Swagger UI.
- **Función general:** documentación viva de la API, derivada del propio código, que además sirve como contrato entre backend y frontend.
- **Aporte a MicO:** es la pieza que permite generar el cliente TypeScript tipado con Orval (Fase 4). Si cambia un campo en el backend, el frontend deja de compilar en lugar de fallar en producción.
- **Rol:** expone `/api/schema/` (OpenAPI) y `/api/docs/` (Swagger).
- **Reemplaza a:** ninguna documentación de la API (el contrato vivía en la cabeza del equipo y en `indicaciones.txt`).

#### django-environ ✅
- **Qué es:** lee variables de entorno y las convierte a tipos de Python (`bool`, `list`, URL de base de datos).
- **Función general:** implementa el principio "12-factor": la configuración y los secretos viven fuera del código.
- **Aporte a MicO:** el código anterior tuvo una clave de MapTiler escrita en un `.jsx`. Aquí `SECRET_KEY` y `DATABASE_URL` son obligatorios y no existen en el repositorio. Si falta alguno, la app no arranca (falla rápido en vez de funcionar insegura).
- **Rol:** `config/settings/base.py`.
- **Reemplaza a:** `python-decouple` + `dj-database-url` (dos librerías) y las claves hardcodeadas.

#### django-cors-headers ✅
- **Qué es:** middleware que agrega las cabeceras CORS.
- **Función general:** permite que un navegador en un origen (la web) llame a una API en otro origen de forma controlada.
- **Aporte a MicO:** lista blanca explícita de orígenes (`CORS_ALLOWED_ORIGINS`). Necesaria además para que la cookie de refresh viaje con `credentials`.
- **Rol:** middleware en `base.py`, orígenes configurables por entorno.
- **Reemplaza a:** la misma librería, pero con un origen fijo en el código.

#### django-filter ✅
- **Qué es:** filtros declarativos para querysets, integrados con DRF.
- **Función general:** búsquedas y filtros por parámetros de URL sin escribir `if` manuales en cada vista.
- **Aporte a MicO:** devuelve la búsqueda de empresas y productos que se rompió en el último commit (`?search=`), de forma reutilizable y probada.
- **Rol:** filtros de productos, catálogo del comercio y pedidos.
- **Reemplaza a:** `if search: queryset.filter(nombre__icontains=...)` repetido a mano en cada vista.

#### psycopg 3 ✅
- **Qué es:** el driver oficial moderno para conectar Python con PostgreSQL.
- **Función general:** traduce las consultas del ORM al protocolo de PostgreSQL.
- **Aporte a MicO:** soporte nativo de async y de *connection pooling*, requisitos para Channels y para escalar. Es el driver que Django recomienda hoy.
- **Rol:** conexión a la base de datos.
- **Reemplaza a:** `psycopg2-binary` (versión antigua, solo síncrona).

#### Pillow ✅
- **Qué es:** biblioteca de procesamiento de imágenes de Python.
- **Función general:** abrir, validar y transformar imágenes.
- **Aporte a MicO:** Django la exige para los campos `ImageField` (logos de comercios, imágenes de productos y foto de perfil). Además valida que lo subido sea realmente una imagen.
- **Rol:** dependencia de los modelos `Merchant`, `Product` y `User`.
- **Reemplaza a:** la misma dependencia ya usada en el código anterior (`pillow==11.3.0`), ahora en la versión 13.

#### PostgreSQL 17 ✅
- **Qué es:** base de datos relacional de código abierto, con transacciones ACID y tipos avanzados.
- **Función general:** almacenamiento persistente y consistente de los datos de la aplicación.
- **Aporte a MicO:** los pedidos y pagos necesitan transacciones fiables y concurrencia real (dos repartidores aceptando el mismo pedido). SQLite bloquea toda la base en cada escritura y no soporta eso.
- **Rol:** servicio `db` de Docker Compose.
- **Reemplaza a:** SQLite en desarrollo (que además nunca representó lo que habría en producción).

#### PostGIS 3.5 + GeoDjango ✅
- **Qué es:** PostGIS es la extensión geoespacial de PostgreSQL (puntos, distancias, polígonos, índices espaciales). GeoDjango es la integración en Django (`PointField`, `Distance`, etc.).
- **Función general:** responder preguntas de ubicación directamente en la base de datos: "¿qué está a menos de 3 km?".
- **Aporte a MicO:** hoy la ubicación son dos `Decimal` (`latitud`, `longitud`) y filtrar "pedidos cercanos" implicaría traer todo a Python. Con PostGIS: empresas dentro de su radio de cobertura, repartidores más cercanos a un local, y validación de que una dirección esté en zona de entrega, todo con índice espacial.
- **Rol:** motor `django.contrib.gis.db.backends.postgis`. Verificado: `/api/v1/health/` devuelve `postgis 3.5`. Requiere GDAL/GEOS/PROJ, ya instalados en la imagen Docker.
- **Reemplaza a:** pares de columnas `Decimal` de latitud/longitud sin índice ni operaciones geográficas.

#### Redis 7 ✅
- **Qué es:** almacén de datos en memoria, clave-valor, con estructuras como listas, conjuntos y pub/sub.
- **Función general:** caché ultrarrápida, colas de mensajes y comunicación entre procesos.
- **Aporte a MicO:** caché, registro de sesiones cerradas, "bus" de Django Channels (un pedido nuevo llega al instante) y *broker* de Celery.
- **Rol:** servicio `redis`, configurado con `REDIS_URL`.
- **Reemplaza a:** nada existente; permite sustituir el *polling* (`setInterval` cada 30 s) del código anterior.

#### Django Channels + channels-redis + Daphne ✅
- **Qué es:** extensión de Django para WebSockets sobre ASGI; channels-redis comunica los procesos y Daphne es el servidor ASGI.
- **Función general:** comunicación bidireccional en tiempo real entre servidor y navegador.
- **Aporte a MicO:** pedidos, estados y posición del repartidor llegan sin recargar ni consultar cada 30 s.
- **Rol:** `config/asgi.py` y `apps/realtime/`. Daphne sirve HTTP y WebSockets (`CMD` de la imagen; en desarrollo lo usa `runserver`).
- **Reemplaza a:** `setInterval` + `axios.get` repetidos.

#### Celery ✅
- **Qué es:** sistema de colas de tareas asíncronas para Python.
- **Función general:** ejecutar trabajo pesado o diferido fuera del ciclo de la petición web.
- **Aporte a MicO:** envía los correos fuera de la petición, caduca pedidos que nadie aceptó y limpia datos vencidos.
- **Rol:** `config/celery.py`, `apps/*/tasks.py` y los servicios `worker` y `beat`.
- **Reemplaza a:** hacer todo dentro de la vista (bloqueando al usuario) o no hacerlo.

#### djangorestframework-simplejwt (configuración reforzada) ✅
- **Qué es:** autenticación con JSON Web Tokens para DRF.
- **Función general:** sesiones sin estado mediante tokens firmados.
- **Aporte a MicO:** se mantiene la librería, pero cambia cómo se usa: *access token* en memoria y *refresh token* en cookie `httpOnly` con rotación y lista negra. Un ataque XSS ya no puede robar la sesión. En el código anterior el token está en `localStorage` y se lee en 36 lugares.
- **Rol:** `apps/accounts/` (servicios de sesión y vistas) y su app `token_blacklist`.
- **Reemplaza a:** el mismo paquete usado con tokens en `localStorage` y sin logout real.

#### structlog + Sentry ✅
- **Qué son:** structlog produce logs estructurados (JSON); Sentry captura y agrupa errores en producción.
- **Función general:** observabilidad: saber qué falla y por qué sin acceder al servidor.
- **Aporte a MicO:** reemplaza los `print(...)` con correos de usuarios y datos de peticiones que hay en el `views.py` anterior, que además filtran datos personales.
- **Rol:** `config/observability.py` y `apps/common/middleware.py`.
- **Reemplaza a:** `print()` y `str(e)` devuelto al cliente.

#### django-storages (S3/R2) ⏳ Fase 7
- **Qué es:** backends de almacenamiento de archivos en la nube para Django.
- **Función general:** guardar archivos subidos (imágenes) fuera del disco del servidor.
- **Aporte a MicO:** las imágenes de productos y logos sobreviven a reinicios y a varias réplicas del servidor.
- **Reemplaza a:** la carpeta local `media/` (que además se servía con `static()` también en producción).

---

### B. Herramientas de calidad del backend

#### uv ✅
- **Qué es:** gestor de paquetes y entornos de Python escrito en Rust, del equipo de Astral.
- **Función general:** instala dependencias, crea entornos virtuales, gestiona la versión de Python y genera un lockfile reproducible.
- **Aporte a MicO:** el `requirements.txt` anterior estaba en UTF-16 (ilegible para muchas herramientas) y arrastraba Flask, Jinja2 y Werkzeug sin usarse. `uv.lock` fija cada dependencia (incluidas las transitivas) con hash: todos instalan exactamente lo mismo. Es entre 10 y 100 veces más rápido que pip.
- **Rol:** `pyproject.toml` + `uv.lock` en `server/`; la imagen Docker usa `uv sync --frozen`.
- **Reemplaza a:** `pip` + `venv` + `requirements.txt`.

#### Ruff ✅
- **Qué es:** linter y formateador de Python escrito en Rust.
- **Función general:** detecta errores, malas prácticas y problemas de seguridad, y da formato uniforme al código.
- **Aporte a MicO:** una sola herramienta, en milisegundos, impone el canon de código. Reglas activadas: errores (`F`), orden de imports (`I`), bugbear (`B`), seguridad estilo bandit (`S`), reglas de Django (`DJ`) y prohibición de `print()` (`T20`), con lo que los `print` de depuración dejan de entrar al repositorio.
- **Rol:** `[tool.ruff]` en `pyproject.toml`; se ejecuta en pre-commit y en CI.
- **Reemplaza a:** flake8 + isort + black + pyupgrade + bandit (cinco herramientas) o, en el código anterior, a nada.

#### mypy + django-stubs + djangorestframework-stubs ✅
- **Qué son:** mypy es un verificador estático de tipos; los *stubs* le enseñan los tipos de Django y DRF.
- **Función general:** detecta errores de tipo antes de ejecutar (pasar `None` donde se espera un `str`, atributos inexistentes).
- **Aporte a MicO:** en modo `strict`, cada función debe declarar sus tipos. Ya encontró problemas en el primer esqueleto (anotaciones incorrectas en las vistas). Su plugin de Django entiende los modelos, así que un `Pedido.estado` mal usado se detecta sin correr la app.
- **Rol:** `mypy` en CI y localmente. Se aplica en modo estricto a `apps/` y `config/`; los tests no se tipan porque factory-boy no publica tipos (se validan con pytest).
- **Reemplaza a:** código sin tipos, donde los errores aparecían en producción.

#### pytest + pytest-django + pytest-cov + factory-boy ✅
- **Qué son:** pytest es el framework de pruebas estándar de Python; pytest-django lo integra con Django; pytest-cov mide cobertura; factory-boy fabrica datos de prueba.
- **Función general:** pruebas automatizadas que verifican que el sistema se comporta como se espera y que no se rompe al cambiar.
- **Aporte a MicO:** el repo anterior tenía `tests.py` vacíos. Las reglas críticas (precios recalculados en el servidor, transiciones de estado válidas, "un cliente no ve pedidos ajenos") necesitan pruebas. Ya corre contra un PostGIS real, no contra un *mock*.
- **Rol:** `server/tests/`; mínimo de cobertura del 80% en servicios (Fase 1).
- **Reemplaza a:** ninguna prueba automatizada (todo se verificaba a mano).

#### pre-commit ✅
- **Qué es:** framework que ejecuta *hooks* de Git antes de cada commit.
- **Función general:** bloquea el código defectuoso antes de que entre al historial.
- **Aporte a MicO:** automatiza la disciplina: nadie puede commitear con formato roto, lint fallido o claves privadas. Ya detectó y corrigió finales de línea mixtos en archivos nuevos.
- **Rol:** `.pre-commit-config.yaml` en la raíz (excluye el código legacy).
- **Reemplaza a:** la revisión manual y la confianza en que "alguien se acordará".

#### Gitleaks ✅
- **Qué es:** escáner de secretos (claves de API, contraseñas, tokens) en el código y el historial de Git.
- **Función general:** evita filtrar credenciales.
- **Aporte a MicO:** la clave de MapTiler estuvo hardcodeada en el repositorio. Gitleaks en pre-commit impide que vuelva a ocurrir.
- **Reemplaza a:** nada (no había control).

#### GitHub Actions (CI) ✅
- **Qué es:** automatización de GitHub que ejecuta flujos de trabajo en cada evento del repositorio.
- **Función general:** integración continua: valida cada cambio en un entorno limpio antes de aceptarlo.
- **Aporte a MicO:** `.github/workflows/ci.yml` corre lint, formato, tipos, tests (con PostGIS y Redis como servicios) y build del frontend en cada push y pull request. Si algo falla, el PR no debería fusionarse.
- **Reemplaza a:** probar "en mi máquina".

---

### C. Infraestructura

#### Docker + Docker Compose ✅
- **Qué es:** Docker empaqueta una aplicación con todo su entorno en un contenedor; Compose define y orquesta varios contenedores en un archivo.
- **Función general:** entornos idénticos en cualquier máquina; "funciona en mi PC" deja de ser un problema.
- **Aporte a MicO:** un `docker compose up` levanta PostGIS, Redis, la API y la web. Resuelve el punto más doloroso de GeoDjango: instalar GDAL/GEOS/PROJ en Windows. Una persona nueva puede ejecutar el proyecto sin instalar nada más. La misma imagen servirá en producción.
- **Rol:** `docker-compose.yml` (6 servicios, con volúmenes persistentes y *healthchecks* en la base y Redis) y `server/Dockerfile` (usuario sin privilegios, capas cacheables).
- **Reemplaza a:** instrucciones manuales de instalación (el README anterior) y a SQLite local.

---

### D. Frontend

#### TypeScript 6 ✅
- **Qué es:** superconjunto tipado de JavaScript que se compila a JS.
- **Función general:** detecta en el editor errores que de otro modo aparecen en ejecución; documenta el código con sus propios tipos.
- **Aporte a MicO:** configurado en `strict`, con `noUncheckedIndexedAccess` y `exactOptionalPropertyTypes`. Un `pedido.empresa.nombre` sobre un valor que puede ser `undefined` deja de compilar. Combinado con el cliente generado por Orval, los datos de la API quedan tipados de punta a punta.
- **Reemplaza a:** JSX sin tipos, donde un campo renombrado en la API rompía pantallas en silencio.

#### Vite 8 ✅
- **Qué es:** herramienta de desarrollo y empaquetado del frontend.
- **Función general:** servidor de desarrollo con recarga instantánea y *build* optimizado para producción.
- **Aporte a MicO:** se mantiene Vite, pero se actualiza a la 8 con alias `@/` y configuración de pruebas. Build verificado: 68 kB de JavaScript comprimido.
- **Reemplaza a:** Vite 5 (el último commit había bajado de 7 a 5 por conflictos).

#### React 19 ✅
- **Qué es:** biblioteca para construir interfaces con componentes.
- **Función general:** modelo declarativo: describes cómo se ve la UI para un estado dado.
- **Aporte a MicO:** se mantiene como pediste. El cambio es de organización: componentes pequeños por *feature* en lugar de páginas de 1342 líneas.
- **Reemplaza a:** el mismo React usado con páginas monolíticas y estilos en línea (84 `style={{}}` solo en una página).

#### Tailwind CSS 4 ✅ + componentes estilo shadcn/ui ✅
- **Qué son:** Tailwind es un framework CSS de utilidades basado en *design tokens*; shadcn/ui es un patrón de componentes accesibles que viven como código del proyecto. Aquí se usan `class-variance-authority`, `clsx`, `tailwind-merge`, `@radix-ui/react-slot`, los iconos de `lucide-react` y la fuente Inter (`@fontsource-variable/inter`, servida por la propia web).
- **Función general:** construir interfaces consistentes rápido, sin CSS global que crece sin control.
- **Aporte a MicO:** la UI actual no tiene canon: `main.css` de 1683 líneas, CSS por página y estilos en línea. Con tokens (colores, espaciado, radios, sombras) en un solo lugar, cambiar la marca (naranja a azul, por ejemplo) es editar una variable. Los campos enlazan etiqueta, ayuda y error para lectores de pantalla.
- **Reemplaza a:** `main.css` global, hojas por página y `style={{}}`.

#### ESLint 9 + typescript-eslint + react-hooks + jsx-a11y ✅
- **Qué es:** analizador estático de JavaScript/TypeScript con plugins.
- **Función general:** detecta errores y malas prácticas durante el desarrollo.
- **Aporte a MicO:** `strictTypeChecked` (reglas que usan los tipos), reglas de hooks (evita errores clásicos de `useEffect`) y `jsx-a11y` (botones sin etiqueta, imágenes sin `alt`), que sostienen el objetivo de accesibilidad WCAG AA.
- **Rol:** `eslint.config.js` (formato *flat*); corre en pre-commit y CI.
- **Reemplaza a:** configuración mínima de ESLint solo para JS.

#### Prettier + prettier-plugin-tailwindcss ✅
- **Qué es:** formateador de código con opiniones fijas; el plugin ordena las clases de Tailwind.
- **Función general:** elimina discusiones de estilo y diffs ruidosos.
- **Aporte a MicO:** el código actual mezcla indentaciones, comillas y finales de línea.
- **Reemplaza a:** formato manual.

#### Vitest + Testing Library + jsdom ✅ / Playwright ⏳ Fase 6 / MSW ⏳ Fase 6
- **Qué son:** Vitest es el runner de pruebas nativo de Vite; Testing Library prueba componentes como los usa una persona (por rol y texto); jsdom simula un navegador; MSW simula la API de red; Playwright automatiza un navegador real para pruebas de extremo a extremo.
- **Función general:** red de seguridad contra regresiones en el frontend.
- **Aporte a MicO:** Vitest y Testing Library cubren navegación por rol, login, registro, verificación y renovación de la sesión (con `fetch` simulado hasta incorporar MSW). En la Fase 6, Playwright cubrirá los tres flujos críticos: cliente compra, empresa acepta, repartidor entrega.
- **Reemplaza a:** ninguna prueba en el frontend anterior.

#### React Router 8 ✅
- **Qué es:** enrutador de React.
- **Función general:** asocia URLs con pantallas y datos.
- **Aporte a MicO:** reemplaza `RoleBasedRoute`, `RoleRedirect` y `PrivateRoute` (tres componentes que se pisan) por *layouts* por rol (`/cliente`, `/comercio`, `/repartidor`) con guardas de ruta. Login y registro se cargan bajo demanda. Corrige el choque de rutas `/:empresaNombre/...`.
- **Reemplaza a:** la navegación actual basada en `localStorage` y `useEffect`.

#### TanStack Query ✅
- **Qué es:** librería de manejo de estado del servidor (caché, reintentos, invalidación).
- **Función general:** sincroniza datos remotos con la UI sin escribir `useEffect` + `useState` a mano.
- **Aporte a MicO:** carga, error, reintento y caché resueltos de forma uniforme.
- **Reemplaza a:** `axios.get` dentro de `useEffect`, repetido en cada página, con URLs `localhost:8000` escritas en unos 15 lugares.

#### Zustand ✅
- **Qué es:** librería mínima de estado global del cliente.
- **Función general:** compartir estado de UI (menú abierto, sesión) entre componentes.
- **Aporte a MicO:** estado explícito y tipado en lugar de leer `localStorage` en 36 sitios.
- **Reemplaza a:** `UserContext` y el acceso directo a `localStorage`.

#### react-hook-form + zod ✅
- **Qué es:** react-hook-form gestiona formularios; zod define esquemas de validación tipados.
- **Función general:** formularios con validación coherente y poco código.
- **Aporte a MicO:** login y registro por rol (y en la Fase 5 direcciones y compra) con las mismas reglas de validación y mensajes consistentes.
- **Reemplaza a:** validación manual con múltiples `useState` por formulario.

#### Orval ✅
- **Qué es:** generador de clientes y hooks TypeScript a partir de un esquema OpenAPI.
- **Función general:** elimina el código manual de llamadas a la API y mantiene sincronizados ambos lados.
- **Aporte a MicO:** consume el esquema de drf-spectacular y produce hooks de TanStack Query tipados. Es la "costura" que hace creíble el objetivo de seguridad de tipos de punta a punta.
- **Reemplaza a:** `utils/cart.js`, `direcciones.js`, `empresa.js`, `user.js` y similares (algunos incluso apuntaban a endpoints que no existen, como `/user/`).

---

### E. Mapas

#### MapLibre GL ✅ + OpenFreeMap ✅ (+ react-map-gl ⏳ Fase 5)
- **Qué son:** MapLibre GL es el motor de mapas vectoriales de código abierto; OpenFreeMap sirve teselas y estilos construidos con datos de OpenStreetMap, gratis y sin clave; react-map-gl es el envoltorio de React.
- **Función general:** mostrar mapas interactivos, marcadores y rutas en el navegador.
- **Aporte a MicO:** se eliminó la dependencia de MapTiler y su clave. Un único módulo (`Frontend/src/utils/mapStyle.js`; la web nueva tendrá mapas en la Fase 5) define el estilo, así que cambiar de proveedor es cambiar una línea. Sin cuotas ni claves que rotar. La atribución a OpenStreetMap es obligatoria por licencia y se mantiene visible.
- **Reemplaza a:** MapTiler (`api.maptiler.com`) con clave en el código fuente.
- **Rutas:** el backend nuevo las calcula detrás de la API ([Rutas](#rutas)). El `Frontend/` anterior aún llama al servidor demo público de OSRM hasta que se elimine.

---

### F. Dónde está cada cosa

| Capa | Herramienta | Estado |
| --- | --- | --- |
| Lenguaje | Python 3.13 · TypeScript 6 | ✅ |
| API | Django 6.1 · DRF · drf-spectacular · django-filter · django-cors-headers | ✅ |
| Config | django-environ | ✅ |
| Datos | PostgreSQL 17 · PostGIS 3.5 · psycopg 3 | ✅ |
| Caché, canales y colas | Redis 7 | ✅ |
| Tiempo real y tareas | Channels · Daphne · Celery | ✅ |
| Auth reforzada | simplejwt con cookie httpOnly | ✅ |
| Observabilidad | structlog · Sentry | ✅ |
| Paquetes y calidad (py) | uv · ruff · mypy · pytest · factory-boy | ✅ |
| Git y CI | pre-commit · gitleaks · GitHub Actions | ✅ |
| Contenedores | Docker · Compose | ✅ |
| Build web | Vite 8 · React 19 | ✅ |
| Estilos | Tailwind 4 · componentes estilo shadcn/ui · lucide | ✅ |
| Calidad web | ESLint 9 · Prettier · Vitest · Testing Library | ✅ |
| Estado y datos web | TanStack Query · Zustand · React Router · RHF + zod · Orval | ✅ |
| E2E y mocks | Playwright · MSW | ⏳ Fase 6 |
| Mapas | MapLibre · OpenFreeMap | ✅ · react-map-gl ⏳ Fase 5 |
