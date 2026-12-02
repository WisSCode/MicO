# Reglas del proyecto MicO

Este archivo lo lee Claude Code al iniciar cada sesión y aplica a cualquier persona que
colabore en el repositorio.

## Documentación

1. **Todo lo implementado se documenta.** Cada herramienta, servicio, variable de entorno,
   comando o decisión de arquitectura nueva se agrega a `README.md` en el mismo cambio que
   la introduce. El `README.md` es la única fuente de documentación (no crear una carpeta
   `docs/` ni archivos sueltos).
2. **Todo lo removido se elimina de la documentación.** Si se quita una librería, servicio,
   archivo o proceso, se borra también toda mención en `README.md` y en comentarios,
   configuración y scripts que la refieran. No se deja documentación obsoleta ni
   "históricos" de lo que ya no existe.
3. **La documentación debe ser reproducible por cualquier persona.** Alguien con acceso al
   repositorio y al archivo `.env` debe poder clonar, ejecutar y probar el proyecto
   siguiendo solo el `README.md`. Por eso:
   - No se escriben rutas absolutas ni datos de una máquina concreta (carpetas de usuario,
     nombres de equipo, unidades, OneDrive, etc.). Se usan rutas relativas a la raíz del repo.
   - Los pasos funcionan en Windows, macOS y Linux, o indican la variante de cada uno.
   - Toda variable necesaria existe en `.env.example` con un valor de ejemplo, nunca real.
   - Las versiones y comandos documentados deben coincidir con los del código.
4. Al terminar una tarea, verificar que lo documentado coincide con lo que existe
   (comandos, puertos, variables, estructura de carpetas).

## Seguridad y repositorio

- Nunca versionar secretos: `.env`, claves, tokens ni credenciales. Solo `.env.example`.
- Todo archivo generado, dependencia instalada, base de datos local, archivo subido por
  usuarios (`media/`) o artefacto de build debe estar cubierto por `.gitignore`.
  Al agregar una herramienta que genera archivos, actualizar `.gitignore` en el mismo cambio.
- No dejar `print()` ni `console.log` de depuración en el código.

## Estructura

- `server/`: API nueva (Django 6, DRF, PostGIS, Redis). Gestor de paquetes: uv.
- `web/`: frontend nuevo (React 19, TypeScript, Tailwind 4, Vite).
- `Backend/` y `Frontend/`: código legacy en proceso de reemplazo; no agregar funcionalidad nueva ahí.

## Comandos de verificación

```bash
docker compose up -d --build                        # levantar el stack
docker compose exec server ruff check .             # lint backend
docker compose exec server mypy                     # tipos backend
docker compose exec server pytest                   # tests backend
cd web && npm run lint && npm run typecheck && npm test && npm run build
```

## Flujo de trabajo

- Los commits siguen Conventional Commits en español (`feat:`, `fix:`, `chore:`, ...).
- `/commit` prepara título, descripción y archivos del cambio, pero no ejecuta el commit.
