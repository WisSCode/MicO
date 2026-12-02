# MicO – Food Delivery App

Aplicación de delivery con roles (Usuario, Empresa, Repartidor) y mapas/rutas en tiempo real.

## Arquitectura

- Frontend: React 18 + Vite + React Router
- Backend: Django + Django REST Framework (JWT)
- DB: SQLite (desarrollo) / PostgreSQL (opcional)
- Mapas: MapLibre GL + MapTiler, OSRM para rutas
- Comunicación: API REST con JWT

## Requisitos del entorno

- Node.js >= 18
- Python >= 3.10
- pip (y virtualenv recomendado)
- Git
- Claves externas:
  - MapTiler Key (Frontend): variable MAPTILER_KEY
  - MEDIA_URL: http://localhost:8000/media/

## Instalación y ejecución (Windows)

1) Backend
```bash
cd Backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

2) Frontend
```bash
cd Frontend
npm install
npm run dev
```
Abrir http://localhost:5173

## Variables de entorno

- Backend/.env (ejemplo en .env.example)
  - SECRET_KEY, DEBUG, ALLOWED_HOSTS
  - DB config (opcional)
- Frontend/.env (ejemplo en .env.example)
  - VITE_API_BASE=http://localhost:8000
  - VITE_MAPTILER_KEY=<tu_key>

## Estructura del proyecto

- Backend/
  - api/: modelos, serializers, vistas, urls
  - users/: modelos y endpoints de usuarios/roles
  - micoback/: settings, asgi/wsgi
  - media/: archivos de imágenes
- Frontend/
  - src/components/: Header, HamburgerMenu, AddressManager, etc.
  - src/pages/: Home, HomeEmpresaPage, HomeRepartidorPage, Cart/Checkout/Orders
  - src/utils/: cart, empresas_public, search, user
  - src/styles/: css global y por sección

## Flujos funcionales principales

Cliente:
- Login/Registro → Home → Empresa → Productos → Detalle → Carrito → Checkout → Estado del Pedido → Historial

Empresa:
- Home Empresa → Productos → Configuración → Pedidos asociados

Repartidor:
- Home Repartidor → Aceptar pedido → Mapa y ruta → Entrega → Perfil

## Protección por roles (RBAC)

- RoleRedirect y RoleBasedRoute.
- Se ocultan carrito y menú hamburguesa en empresa y repartidor.
- Header muestra navegación específica por rol.

## Endpoints clave

- Pedidos:
  - GET /api/pedidos/
  - POST /api/pedidos/crear-multiple/
  - GET /api/pedidos/historial/
- Carrito:
  - POST /api/cart/add-item/
  - GET /api/cart/my-cart/
  - POST /api/cart/clear-cart/
- Público:
  - Empresas públicas y búsqueda combinada (utils/empresas_public.js, utils/search.js)

## Ejemplo de uso

1. Inicia backend y frontend.
2. Regístrate e inicia sesión como usuario normal.
3. Selecciona una empresa, añade productos al carrito.
4. Realiza checkout; verifica estado del pedido en OrderPage y luego en OrderHistoryPage.

## Troubleshooting

- 401 Unauthorized: token expirado → vuelve a iniciar sesión.
- Mapas no cargan: verifica VITE_MAPTILER_KEY y conexión a internet.
- OSRM sin ruta: se dibuja línea directa como fallback.
- Imágenes: MEDIA_URL accesible desde http://localhost:8000/media/.

## Contribuir

- Estándares: ESLint (frontend), flake8 opcional (backend).
- PRs con descripción y pruebas básicas.
- Actualiza README cuando agregues módulos/funcionalidades.

## Créditos y licencias

- Equipo: Frontend, Backend, Diseño.
- Imágenes: Unsplash (según indicación).
- Licencia: especificar (MIT/GPL/otro).
