# Justificantes UTNG — versión web

Migración de la aplicación de escritorio (Java Swing + MySQL) a una aplicación web.
Backend en **Flask** (Python 3.9+) con **SQL Server** como base de datos; la interfaz es HTML/JS sin frameworks.

## Requisitos

- SQL Server (Express o Developer sirven) encendido.
- Un driver ODBC de SQL Server. Windows ya trae uno llamado «SQL Server»; si quieres el nuevo, instala
  «ODBC Driver 18 for SQL Server». El programa elige solo el que encuentre.

## Ejecutar

```bash
python -m venv .venv && source .venv/bin/activate     # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
# abre http://localhost:3000
```

Al arrancar, `app.py` crea la base de datos **JustificantesUTNG**, sus tablas y los usuarios iniciales si no existen.
Si prefieres crearla a mano, abre `database/justificantes_sqlserver.sql` en SQL Server Management Studio y ejecútalo (F5).

### Configurar la conexión

Por defecto se conecta a `localhost` con autenticación de Windows. Si tu servidor es distinto, define estas variables antes de `python app.py`:

| Variable | Para qué | Ejemplo |
|---|---|---|
| `DB_SERVER` | Servidor e instancia | `localhost\SQLEXPRESS` (si instalaste SQL Server Express) |
| `DB_NAME` | Nombre de la base de datos | `JustificantesUTNG` |
| `DB_USER` / `DB_PASSWORD` | Usuario de SQL Server (déjalos vacíos para usar autenticación de Windows) | `sa` / `TuContraseña` |
| `DB_DRIVER` | Forzar un driver ODBC | `ODBC Driver 17 for SQL Server` |

Ejemplo en Windows (CMD):

```bat
set DB_SERVER=localhost\SQLEXPRESS
python app.py
```

Opcional, para cargar alumnos de ejemplo:  `python seed_demo.py`.
Otras variables: `PORT` (3000), `HOST` (127.0.0.1) y `SECRET_KEY` (si no se define, se genera en `data/secret.key`).
Para producción usa un servidor WSGI, por ejemplo `gunicorn app:app`.

En el primer arranque se crean los tipos de empleado (10 Director, 11 Secretaría, 12 Tutor) y tres usuarios.
**Cambia estas contraseñas desde Empleados antes de usarlo en serio:**

| Usuario    | Contraseña    | Rol        |
|------------|---------------|------------|
| director   | director123   | Director(a)|
| secretaria | secretaria123 | Secretaría |
| tutor      | tutor123      | Tutor(a)   |

Los alumnos entran con su número de control (pestaña «Soy alumno»), igual que en la app original.

## Qué se migró

| App de escritorio | Web |
|---|---|
| PantallaAutenticar (+ sesión de alumno) | Pantalla de inicio de sesión con pestañas Personal / Alumno |
| Modulos / ModulosTutor | Página de módulos según rol |
| Secretaria + DetallesJustificantes | «Justificantes solicitados» + detalle con estatus (Revisando / Validado / Rechazado) y «Marcar con error» |
| Justificantes + JustificanteGeneral | Formulario y listado en una sola pantalla; regla de máximo 3 por alumno y cuatrimestre; contadores anteriores / actual / restantes |
| Alumnos, Empleados, ModuloTipoEmpleado, Tutorados (+ vistas «General») | CRUD con tabla de consulta y buscador en la misma pantalla |

## Permisos (aplicados en el servidor)

- **Director(a):** todo.
- **Secretaría:** ve todas las solicitudes, cambia estatus y marca errores.
- **Tutor(a):** crea justificantes (a su nombre), ve y corrige solo los suyos mientras estén en «Revisando» o «Error»; gestiona alumnos; consulta sus grupos.
- **Alumno:** solicita justificantes para su propio número de control y consulta solo los suyos.

## Cambios respecto a la app original

- Contraseñas guardadas con hash (scrypt (werkzeug)) en lugar de texto plano; nunca se envían al navegador.
- Todas las consultas SQL son parametrizadas y los permisos se validan en el servidor, no solo ocultando botones.
- Si la secretaria marca «Error» debe escribir qué corregir; el tutor lo ve, corrige y el justificante vuelve a «Revisando».
- Al borrar o mover un justificante los contadores (anteriores / restantes) se recalculan.
- La base de datos es SQL Server (base `JustificantesUTNG`). Las tablas conservan los nombres y columnas del proyecto original (`alumno`, `empleado`, `tipoempleado`, `tutorado`, `justificante`). Las pantallas CrearCuenta/ActualizarCuenta y la tabla `usuario` no estaban enlazadas a ningún flujo y no se migraron.

## Pruebas

`python test/test_api.py` (usa otra base llamada `JustificantesUTNG_test`, que borra y vuelve a crear; no toca la tuya).

## Estructura

```
app.py           aplicación Flask: API, reglas de negocio, conexión y tablas de SQL Server
database/        script .sql para crear la base en SSMS
seed_demo.py     alumnos de ejemplo
requirements.txt
public/          interfaz (index.html, app.js, styles.css, img/)
test/test_api.py pruebas de la API
```
