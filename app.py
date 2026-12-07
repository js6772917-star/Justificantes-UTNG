"""Sistema de Justificantes UTNG - versión web en Flask (SQL Server)."""
import os
import re
import secrets
import time
from datetime import date, datetime, timedelta

import pyodbc
from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")

# ---- Conexión a SQL Server (se puede cambiar con variables de entorno) ----
DB_SERVER = os.environ.get("DB_SERVER", "localhost")          # p. ej. localhost\SQLEXPRESS
DB_NAME = os.environ.get("DB_NAME", "JustificantesUTNG")
DB_USER = os.environ.get("DB_USER", "")                        # vacío = autenticación de Windows
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
DB_DRIVER = os.environ.get("DB_DRIVER", "")                    # vacío = se detecta solo
# En el hosting la base ya se crea desde su panel: DB_CREAR=0 evita intentar crearla.
DB_CREAR = os.environ.get("DB_CREAR", "1") == "1"

MAX_JUSTIFICANTES = 3  # por alumno y cuatrimestre
CUATRIMESTRES = ["Enero-Abril", "Mayo-Agosto", "Septiembre-Diciembre"]
MOTIVOS = ["Salud", "Personales", "Académicos"]
ESTATUS = ["Revisando", "Validado", "Rechazado", "Error"]
DIAS = ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes"]
DIRECTOR, SECRETARIA, TUTOR = 10, 11, 12

if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", DB_NAME):
    raise SystemExit("DB_NAME solo puede tener letras, números y guion bajo.")
os.makedirs(DATA_DIR, exist_ok=True)

# Mismas tablas y columnas del proyecto original. Cada elemento es una sentencia T-SQL.
SCHEMA = [
    """IF OBJECT_ID('dbo.tipoempleado', 'U') IS NULL
    CREATE TABLE dbo.tipoempleado (
      idTipoEmpleado INT NOT NULL CONSTRAINT PK_tipoempleado PRIMARY KEY,
      area  NVARCHAR(100) NOT NULL,
      cargo NVARCHAR(100) NOT NULL)""",
    """IF OBJECT_ID('dbo.empleado', 'U') IS NULL
    CREATE TABLE dbo.empleado (
      idEmpleado     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_empleado PRIMARY KEY,
      nombre         NVARCHAR(100) NOT NULL,
      apellidoPat    NVARCHAR(100) NOT NULL,
      apellidoMat    NVARCHAR(100) NOT NULL,
      extensionTel   INT NOT NULL,
      fechaRegistro  DATETIME2(0) NOT NULL,
      fechaUltimoAcc DATETIME2(0) NOT NULL,
      nombreUsuario  NVARCHAR(50) NOT NULL CONSTRAINT UQ_empleado_usuario UNIQUE,
      contrasena     NVARCHAR(255) NOT NULL,
      idTipoEmpleado INT NOT NULL CONSTRAINT FK_empleado_tipo REFERENCES dbo.tipoempleado(idTipoEmpleado))""",
    """IF OBJECT_ID('dbo.alumno', 'U') IS NULL
    CREATE TABLE dbo.alumno (
      noControl   NVARCHAR(20) NOT NULL CONSTRAINT PK_alumno PRIMARY KEY,
      nombre      NVARCHAR(100) NOT NULL,
      apellidoPat NVARCHAR(100) NOT NULL,
      apellidoMat NVARCHAR(100) NOT NULL,
      telefono    NVARCHAR(20) NOT NULL CONSTRAINT DF_alumno_telefono DEFAULT '')""",
    """IF OBJECT_ID('dbo.tutorado', 'U') IS NULL
    CREATE TABLE dbo.tutorado (
      idEmpleado   INT NOT NULL CONSTRAINT FK_tutorado_empleado REFERENCES dbo.empleado(idEmpleado) ON DELETE CASCADE,
      grupo        NVARCHAR(20) NOT NULL,
      cuatrimestre NVARCHAR(40) NOT NULL,
      CONSTRAINT PK_tutorado PRIMARY KEY (idEmpleado, grupo))""",
    """IF OBJECT_ID('dbo.justificante', 'U') IS NULL
    CREATE TABLE dbo.justificante (
      idJustificante      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_justificante PRIMARY KEY,
      noControl           NVARCHAR(20) NOT NULL CONSTRAINT FK_justificante_alumno REFERENCES dbo.alumno(noControl),
      idEmpleado          INT NOT NULL CONSTRAINT FK_justificante_empleado REFERENCES dbo.empleado(idEmpleado),
      estatusJustificante NVARCHAR(20) NOT NULL CONSTRAINT DF_justificante_estatus DEFAULT 'Revisando',
      justAnt             INT NOT NULL CONSTRAINT DF_justificante_ant DEFAULT 0,
      justRest            INT NOT NULL CONSTRAINT DF_justificante_rest DEFAULT 3,
      justAct             INT NOT NULL CONSTRAINT DF_justificante_act DEFAULT 1,
      motivo              NVARCHAR(30) NOT NULL,
      fechaSolicitud      DATE NOT NULL,
      diaJustificados     NVARCHAR(100) NOT NULL,
      cuatrimestre        NVARCHAR(40) NOT NULL,
      observaciones       NVARCHAR(1000) NOT NULL CONSTRAINT DF_justificante_obs DEFAULT '')""",
    """IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_just_alumno')
    CREATE INDEX idx_just_alumno ON dbo.justificante(noControl, cuatrimestre)""",
]


def now_stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def odbc_driver():
    if DB_DRIVER:
        return DB_DRIVER
    instalados = pyodbc.drivers()
    # "SQL Server" viene incluido en Windows; los otros dos son los drivers nuevos de Microsoft.
    for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"):
        if d in instalados:
            return d
    raise SystemExit("No hay un driver ODBC de SQL Server instalado. Instala 'ODBC Driver 18 for SQL Server'.")


def conn_str(database):
    driver = odbc_driver()
    partes = [f"DRIVER={{{driver}}}", f"SERVER={DB_SERVER}", f"DATABASE={database}"]
    if DB_USER:
        partes += [f"UID={DB_USER}", f"PWD={DB_PASSWORD}"]
    else:
        partes.append("Trusted_Connection=yes")
    if driver != "SQL Server":
        partes += ["TrustServerCertificate=yes", "MARS_Connection=yes"]
    return ";".join(partes) + ";"


def connect(database=None):
    return pyodbc.connect(conn_str(database or DB_NAME), autocommit=True, timeout=10)


def connect_con_reintentos(database=None, intentos=6):
    # La base está en otro servidor: si la primera conexión falla, se reintenta.
    for i in range(1, intentos + 1):
        try:
            return connect(database)
        except pyodbc.Error as e:
            if i == intentos:
                raise
            print(f"La base no responde todavía (intento {i}/{intentos}): {e}. Reintentando en 10 s...")
            time.sleep(10)


def init_db(reset=False):
    # 1) Crea la base de datos si no existe (conectándose a master). En el hosting se omite (DB_CREAR=0).
    if DB_CREAR:
        m = connect_con_reintentos("master")
        if reset and DB_NAME.endswith("_test"):  # solo para las pruebas automáticas
            m.execute(f"IF DB_ID('{DB_NAME}') IS NOT NULL BEGIN "
                      f"ALTER DATABASE [{DB_NAME}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [{DB_NAME}]; END")
        m.execute(f"IF DB_ID('{DB_NAME}') IS NULL CREATE DATABASE [{DB_NAME}]")
        m.close()
    # 2) Crea las tablas y los datos iniciales.
    con = connect_con_reintentos()
    for sentencia in SCHEMA:
        con.execute(sentencia)
    if con.execute("SELECT COUNT(*) FROM tipoempleado").fetchone()[0] == 0:
        for tipo in [(10, "Dirección", "Director(a)"), (11, "Secretaría", "Secretari@"), (12, "Tutoría", "Tutor(a)")]:
            con.execute("INSERT INTO tipoempleado (idTipoEmpleado, area, cargo) VALUES (?,?,?)", tipo)
    if con.execute("SELECT COUNT(*) FROM empleado").fetchone()[0] == 0:
        n = now_stamp()
        for nombre, ap, ext, usr, pwd, tipo in [
            ("Directora", "General", 100, "director", "director123", 10),
            ("Secretaria", "General", 101, "secretaria", "secretaria123", 11),
            ("Tutor", "General", 102, "tutor", "tutor123", 12)]:
            con.execute("""INSERT INTO empleado (nombre,apellidoPat,apellidoMat,extensionTel,fechaRegistro,fechaUltimoAcc,
                           nombreUsuario,contrasena,idTipoEmpleado) VALUES (?,?,?,?,?,?,?,?,?)""",
                        (nombre, ap, "UTNG", ext, n, n, usr, generate_password_hash(pwd), tipo))
        print("Base de datos nueva. Usuarios: director/director123, secretaria/secretaria123, tutor/tutor123 (cámbialos).")
    con.close()


def secret_key():
    path = os.path.join(DATA_DIR, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    return open(path).read().strip()


init_db(reset=os.environ.get("DB_RESET") == "1")
app = Flask(__name__, static_folder=os.path.join(BASE, "public"), static_url_path="")
# Render pone un proxy delante de la app: así Flask ve la IP real del usuario (límite de intentos de login).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=100 * 1024,
)


def db():
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def close_db(_):
    con = g.pop("db", None)
    if con is not None:
        con.close()


# ------------------------------------------------------------ errores y utilidades
class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def bad(m): return HttpError(400, m)
def forbidden(): return HttpError(403, "No tienes permiso para esta acción.")
def not_found(m="No encontrado."): return HttpError(404, m)


@app.errorhandler(HttpError)
def on_http_error(e):
    return jsonify(error=e.message), e.status


@app.errorhandler(413)
def on_413(_): return jsonify(error="Solicitud demasiado grande."), 413


@app.errorhandler(404)
def on_404(_): return jsonify(error="No encontrado."), 404


@app.errorhandler(405)
def on_405(_): return jsonify(error="Método no permitido."), 405


@app.errorhandler(pyodbc.DataError)
def on_data_error(_): return jsonify(error="Algún dato es demasiado largo o no tiene el formato correcto."), 400


@app.errorhandler(Exception)
def on_error(e):
    app.logger.exception(e)
    return jsonify(error="Error interno del servidor."), 500


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
    return r


def s_(v): return "" if v is None else str(v).strip()


def required(obj, fields):
    for k, label in fields.items():
        if not s_(obj.get(k)):
            raise bad(f"Ingresar {label}.")


def to_int(v, label):
    try:
        if isinstance(v, bool) or (isinstance(v, float) and not v.is_integer()):
            raise ValueError
        return int(str(v).strip())
    except ValueError:
        raise bad(f"{label} debe ser un número entero.")


def body():
    if not (request.content_type or "").startswith("application/json"):
        raise HttpError(415, "Se esperaba JSON.")
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise bad("JSON no válido.")
    return data


def tx(fn):
    """Ejecuta fn(con) dentro de una transacción: si algo falla se deshace todo."""
    con = db()
    con.autocommit = False
    try:
        r = fn(con)
        con.commit()
        return r
    except BaseException:
        con.rollback()
        raise
    finally:
        con.autocommit = True


def integrity(e, fk_msg=None):
    # Números de error de SQL Server: 547 = llave foránea, 2627/2601 = llave primaria o UNIQUE repetida.
    m = str(e)
    if "(547)" in m and fk_msg:
        return HttpError(409, fk_msg)
    if "(2627)" in m or "(2601)" in m:
        return HttpError(409, "Ya existe un registro con esa clave.")
    return HttpError(409, fk_msg or "No se pudo completar por una relación con otros registros.")


def valor(v):
    # Las fechas de SQL Server se mandan como texto, igual que antes ("2026-11-24", "2026-11-24 07:30:00").
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    return v


def a_dict(cursor, r):
    columnas = [c[0] for c in cursor.description]
    return {k: valor(v) for k, v in zip(columnas, r)}


def rows(q, *a):
    c = db().execute(q, *a)
    return [a_dict(c, r) for r in c.fetchall()]


def one(q, *a):
    c = db().execute(q, *a)
    r = c.fetchall()  # se leen todos para dejar libre la conexión
    return a_dict(c, r[0]) if r else None


# ------------------------------------------------------------ sesión y permisos
def cur():
    return session if session.get("rol") is not None else None


def require_auth():
    s = cur()
    if not s:
        raise HttpError(401, "Inicia sesión.")
    return s


def require_staff(*roles):
    s = require_auth()
    if s["rol"] == "alumno" or (roles and s["rol"] not in roles):
        raise forbidden()
    return s


_attempts = {}


def check_login_rate():
    ip = request.remote_addr or "?"
    now = time.time()
    a = [t for t in _attempts.get(ip, []) if now - t < 600]
    _attempts[ip] = a
    if len(a) >= 10:
        raise HttpError(429, "Demasiados intentos. Espera unos minutos.")
    return lambda: a.append(now)


def start_session(**data):
    session.clear()
    session.permanent = True
    session.update(data)


# ------------------------------------------------------------ autenticación
@app.post("/api/login")
def login():
    fail = check_login_rate()
    b = body()
    required(b, {"usuario": "el usuario", "contrasena": "la contraseña"})
    e = one("SELECT * FROM empleado WHERE nombreUsuario=?", s_(b["usuario"]))
    if not e or not check_password_hash(e["contrasena"], str(b["contrasena"])):
        fail()
        raise HttpError(401, "Usuario o contraseña incorrectos.")
    if e["idTipoEmpleado"] not in (DIRECTOR, SECRETARIA, TUTOR):
        raise HttpError(403, "No pertenece a ningún módulo.")
    db().execute("UPDATE empleado SET fechaUltimoAcc=? WHERE idEmpleado=?", (now_stamp(), e["idEmpleado"]))
    nombre = f"{e['nombre']} {e['apellidoPat']}"
    start_session(rol=e["idTipoEmpleado"], idEmpleado=e["idEmpleado"], nombre=nombre)
    return jsonify(rol=e["idTipoEmpleado"], nombre=nombre, idEmpleado=e["idEmpleado"])


@app.post("/api/login-alumno")
def login_alumno():
    fail = check_login_rate()
    nc = s_(body().get("noControl"))
    if not nc:
        raise bad("Por favor ingresa un número de control.")
    a = one("SELECT * FROM alumno WHERE noControl=?", nc)
    if not a:
        fail()
        raise HttpError(401, "El número de control no está registrado.")
    nombre = f"{a['nombre']} {a['apellidoPat']}"
    start_session(rol="alumno", noControl=a["noControl"], nombre=nombre)
    return jsonify(rol="alumno", nombre=nombre, noControl=a["noControl"])


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
def me():
    s = cur()
    if not s:
        return jsonify(autenticado=False)
    return jsonify(autenticado=True, rol=s["rol"], nombre=s["nombre"],
                   idEmpleado=s.get("idEmpleado"), noControl=s.get("noControl"))


@app.get("/api/catalogos")
def catalogos():
    require_auth()
    return jsonify(cuatrimestres=CUATRIMESTRES, motivos=MOTIVOS, estatus=ESTATUS, dias=DIAS,
                   maxJustificantes=MAX_JUSTIFICANTES)


# ------------------------------------------------------------ alumnos
def clean_alumno(b):
    required(b, {"noControl": "Número de Control", "nombre": "Nombres", "apellidoPat": "Apellido paterno",
                 "apellidoMat": "Apellido materno"})
    tel = s_(b.get("telefono"))
    if tel and not re.fullmatch(r"[0-9 +()\-]{7,15}", tel):
        raise bad("El teléfono no es válido.")
    return dict(noControl=s_(b["noControl"]), nombre=s_(b["nombre"]), apellidoPat=s_(b["apellidoPat"]),
                apellidoMat=s_(b["apellidoMat"]), telefono=tel)


@app.get("/api/alumnos")
def alumnos_list():
    require_staff(DIRECTOR, TUTOR)
    q = f"%{s_(request.args.get('q'))}%"
    return jsonify(rows("""SELECT * FROM alumno WHERE noControl LIKE ? OR nombre LIKE ? OR apellidoPat LIKE ?
                           OR apellidoMat LIKE ? ORDER BY noControl""", q, q, q, q))


@app.get("/api/alumnos/<nc>")
def alumnos_get(nc):
    require_staff(DIRECTOR, TUTOR)
    a = one("SELECT * FROM alumno WHERE noControl=?", nc)
    if not a:
        raise not_found("No se encontró ningún alumno con ese número de control.")
    return jsonify(a)


@app.post("/api/alumnos")
def alumnos_create():
    require_staff(DIRECTOR, TUTOR)
    a = clean_alumno(body())
    try:
        db().execute("INSERT INTO alumno (noControl,nombre,apellidoPat,apellidoMat,telefono) VALUES (?,?,?,?,?)",
                     (a["noControl"], a["nombre"], a["apellidoPat"], a["apellidoMat"], a["telefono"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return jsonify(a)


@app.put("/api/alumnos/<nc>")
def alumnos_update(nc):
    require_staff(DIRECTOR, TUTOR)
    a = clean_alumno({**body(), "noControl": nc})
    r = db().execute("UPDATE alumno SET nombre=?,apellidoPat=?,apellidoMat=?,telefono=? WHERE noControl=?",
                     (a["nombre"], a["apellidoPat"], a["apellidoMat"], a["telefono"], a["noControl"]))
    if not r.rowcount:
        raise not_found("No se encontró ningún alumno con ese número de control.")
    return jsonify(a)


@app.delete("/api/alumnos/<nc>")
def alumnos_delete(nc):
    require_staff(DIRECTOR, TUTOR)
    try:
        r = db().execute("DELETE FROM alumno WHERE noControl=?", (nc,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: el alumno tiene justificantes registrados.")
    if not r.rowcount:
        raise not_found("No se encontró ningún alumno con ese número de control.")
    return jsonify(ok=True)


# ------------------------------------------------------------ tipos de empleado
def clean_tipo(b):
    required(b, {"idTipoEmpleado": "Clave", "area": "Área", "cargo": "Cargo"})
    return dict(idTipoEmpleado=to_int(b["idTipoEmpleado"], "La clave"), area=s_(b["area"]), cargo=s_(b["cargo"]))


@app.get("/api/tipos")
def tipos_list():
    require_staff(DIRECTOR)
    return jsonify(rows("SELECT * FROM tipoempleado ORDER BY idTipoEmpleado"))


@app.post("/api/tipos")
def tipos_create():
    require_staff(DIRECTOR)
    t = clean_tipo(body())
    try:
        db().execute("INSERT INTO tipoempleado (idTipoEmpleado,area,cargo) VALUES (?,?,?)",
                     (t["idTipoEmpleado"], t["area"], t["cargo"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return jsonify(t)


@app.put("/api/tipos/<id>")
def tipos_update(id):
    require_staff(DIRECTOR)
    t = clean_tipo({**body(), "idTipoEmpleado": id})
    r = db().execute("UPDATE tipoempleado SET area=?,cargo=? WHERE idTipoEmpleado=?",
                     (t["area"], t["cargo"], t["idTipoEmpleado"]))
    if not r.rowcount:
        raise not_found("No se encontró ese tipo de empleado.")
    return jsonify(t)


@app.delete("/api/tipos/<int:id>")
def tipos_delete(id):
    require_staff(DIRECTOR)
    try:
        r = db().execute("DELETE FROM tipoempleado WHERE idTipoEmpleado=?", (id,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: hay empleados con este tipo.")
    if not r.rowcount:
        raise not_found("No se encontró ese tipo de empleado.")
    return jsonify(ok=True)


# ------------------------------------------------------------ empleados (nunca se devuelve la contraseña)
EMP_COLS = "idEmpleado,nombre,apellidoPat,apellidoMat,extensionTel,fechaRegistro,fechaUltimoAcc,nombreUsuario,idTipoEmpleado"


def clean_empleado(b, creando):
    required(b, {"nombre": "Nombre", "apellidoPat": "Apellido Paterno", "apellidoMat": "Apellido Materno",
                 "extensionTel": "Extensión de Teléfono", "nombreUsuario": "Nombre de Usuario",
                 "idTipoEmpleado": "Tipo de Empleado"})
    pwd = s_(b.get("contrasena"))
    if creando and not pwd:
        raise bad("Ingresar Contraseña.")
    if pwd and len(pwd) < 6:
        raise bad("La contraseña debe tener al menos 6 caracteres.")
    tipo = to_int(b["idTipoEmpleado"], "El tipo de empleado")
    if not one("SELECT 1 FROM tipoempleado WHERE idTipoEmpleado=?", tipo):
        raise bad("El tipo de empleado no existe.")
    return dict(nombre=s_(b["nombre"]), apellidoPat=s_(b["apellidoPat"]), apellidoMat=s_(b["apellidoMat"]),
                extensionTel=to_int(b["extensionTel"], "La extensión"), nombreUsuario=s_(b["nombreUsuario"]),
                contrasena=pwd, idTipoEmpleado=tipo)


@app.get("/api/tutores")
def tutores():
    require_auth()
    return jsonify(rows("SELECT idEmpleado,nombre,apellidoPat,apellidoMat FROM empleado "
                        "WHERE idTipoEmpleado=? ORDER BY nombre", TUTOR))


@app.get("/api/empleados")
def empleados_list():
    require_staff(DIRECTOR)
    return jsonify(rows(f"SELECT {EMP_COLS} FROM empleado ORDER BY idEmpleado"))


@app.get("/api/empleados/<int:id>")
def empleados_get(id):
    require_staff(DIRECTOR)
    e = one(f"SELECT {EMP_COLS} FROM empleado WHERE idEmpleado=?", id)
    if not e:
        raise not_found("No se encontró ningún empleado con ese ID.")
    return jsonify(e)


@app.post("/api/empleados")
def empleados_create():
    require_staff(DIRECTOR)
    e = clean_empleado(body(), True)
    n = now_stamp()
    try:
        r = db().execute("""INSERT INTO empleado (nombre,apellidoPat,apellidoMat,extensionTel,fechaRegistro,fechaUltimoAcc,
                            nombreUsuario,contrasena,idTipoEmpleado) OUTPUT INSERTED.idEmpleado
                            VALUES (?,?,?,?,?,?,?,?,?)""",
                         (e["nombre"], e["apellidoPat"], e["apellidoMat"], e["extensionTel"], n, n,
                          e["nombreUsuario"], generate_password_hash(e["contrasena"]), e["idTipoEmpleado"]))
    except pyodbc.IntegrityError:
        raise HttpError(409, "Ese nombre de usuario ya está en uso.")
    return jsonify(idEmpleado=r.fetchone()[0])


@app.put("/api/empleados/<int:id>")
def empleados_update(id):
    require_staff(DIRECTOR)
    e = clean_empleado(body(), False)
    try:
        r = db().execute("UPDATE empleado SET nombre=?,apellidoPat=?,apellidoMat=?,extensionTel=?,nombreUsuario=?,"
                         "idTipoEmpleado=? WHERE idEmpleado=?",
                         (e["nombre"], e["apellidoPat"], e["apellidoMat"], e["extensionTel"], e["nombreUsuario"],
                          e["idTipoEmpleado"], id))
    except pyodbc.IntegrityError:
        raise HttpError(409, "Ese nombre de usuario ya está en uso.")
    if not r.rowcount:
        raise not_found("No se encontró ningún empleado con ese ID.")
    if e["contrasena"]:
        db().execute("UPDATE empleado SET contrasena=? WHERE idEmpleado=?", (generate_password_hash(e["contrasena"]), id))
    return jsonify(ok=True)


@app.delete("/api/empleados/<int:id>")
def empleados_delete(id):
    s = require_staff(DIRECTOR)
    if s.get("idEmpleado") == id:
        raise bad("No puedes eliminar tu propia cuenta.")
    try:
        r = db().execute("DELETE FROM empleado WHERE idEmpleado=?", (id,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: el empleado tiene justificantes asociados.")
    if not r.rowcount:
        raise not_found("No se encontró ningún empleado con ese ID.")
    return jsonify(ok=True)


# ------------------------------------------------------------ tutorados
def clean_tutorado(b):
    required(b, {"idEmpleado": "el ID del tutor", "grupo": "el grupo", "cuatrimestre": "el cuatrimestre"})
    ide = to_int(b["idEmpleado"], "El ID del tutor")
    emp = one("SELECT idTipoEmpleado FROM empleado WHERE idEmpleado=?", ide)
    if not emp:
        raise bad("El empleado no existe.")
    if emp["idTipoEmpleado"] != TUTOR:
        raise bad("El empleado indicado no es tutor.")
    return dict(idEmpleado=ide, grupo=s_(b["grupo"]).upper(), cuatrimestre=s_(b["cuatrimestre"]))


@app.get("/api/tutorados")
def tutorados_list():
    s = require_staff(DIRECTOR, TUTOR)
    ide = s_(request.args.get("idEmpleado"))
    if s["rol"] == TUTOR:
        ide = str(s["idEmpleado"])
    base = ("SELECT t.*, e.nombre AS tutorNombre, e.apellidoPat AS tutorApellidoPat FROM tutorado t "
            "JOIN empleado e ON e.idEmpleado=t.idEmpleado")
    if ide:
        return jsonify(rows(base + " WHERE t.idEmpleado=? ORDER BY t.grupo", to_int(ide, "El ID")))
    return jsonify(rows(base + " ORDER BY t.idEmpleado, t.grupo"))


@app.post("/api/tutorados")
def tutorados_create():
    require_staff(DIRECTOR)
    t = clean_tutorado(body())
    try:
        db().execute("INSERT INTO tutorado (idEmpleado,grupo,cuatrimestre) VALUES (?,?,?)",
                     (t["idEmpleado"], t["grupo"], t["cuatrimestre"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return jsonify(t)


@app.put("/api/tutorados/<int:id>/<grupo>")
def tutorados_update(id, grupo):
    require_staff(DIRECTOR)
    t = clean_tutorado({**body(), "idEmpleado": id})
    try:
        r = db().execute("UPDATE tutorado SET grupo=?, cuatrimestre=? WHERE idEmpleado=? AND grupo=?",
                         (t["grupo"], t["cuatrimestre"], id, grupo))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    if not r.rowcount:
        raise not_found("No se encontró ese grupo para el tutor.")
    return jsonify(t)


@app.delete("/api/tutorados/<int:id>/<grupo>")
def tutorados_delete(id, grupo):
    require_staff(DIRECTOR)
    if not db().execute("DELETE FROM tutorado WHERE idEmpleado=? AND grupo=?", (id, grupo)).rowcount:
        raise not_found("No se encontró ese grupo para el tutor.")
    return jsonify(ok=True)


# ------------------------------------------------------------ justificantes
JUST_SELECT = """
  SELECT j.*, a.nombre AS alumnoNombre, a.apellidoPat AS alumnoApellidoPat, a.apellidoMat AS alumnoApellidoMat,
         a.telefono AS alumnoTelefono, e.nombre AS tutorNombre, e.apellidoPat AS tutorApellidoPat
  FROM justificante j
  JOIN alumno a ON a.noControl = j.noControl
  JOIN empleado e ON e.idEmpleado = j.idEmpleado"""


def usados(con, nc, cu, excluir=0):
    # UPDLOCK/HOLDLOCK: dentro de una transacción evita que dos solicitudes a la vez pasen el límite de 3.
    return con.execute("SELECT COUNT(*) FROM justificante WITH (UPDLOCK, HOLDLOCK) "
                       "WHERE noControl=? AND cuatrimestre=? AND idJustificante<>?",
                       (nc, cu, excluir)).fetchone()[0]


def recalcular(con, nc, cu):
    ids = [r[0] for r in con.execute("SELECT idJustificante FROM justificante WHERE noControl=? AND cuatrimestre=? "
                                     "ORDER BY idJustificante", (nc, cu))]
    for i, jid in enumerate(ids):
        con.execute("UPDATE justificante SET justAnt=?, justAct=1, justRest=? WHERE idJustificante=?",
                    (i, max(0, MAX_JUSTIFICANTES - (i + 1)), jid))


def clean_justificante(b, sin_estatus=False):
    required(b, {"noControl": "el número de control", "idEmpleado": "el tutor", "cuatrimestre": "el cuatrimestre",
                 "motivo": "el motivo"})
    cu, mo = s_(b["cuatrimestre"]), s_(b["motivo"])
    if cu not in CUATRIMESTRES:
        raise bad("Selecciona un cuatrimestre válido.")
    if mo not in MOTIVOS:
        raise bad("Selecciona un motivo válido.")
    d = b.get("diaJustificados")
    d = d if isinstance(d, list) else s_(d).split(",")
    d = [s_(x) for x in d if s_(x)]
    if not d:
        raise bad("Selecciona al menos un día justificado.")
    if any(x not in DIAS for x in d):
        raise bad("Día no válido.")
    out = dict(noControl=s_(b["noControl"]), idEmpleado=to_int(b["idEmpleado"], "El tutor"), cuatrimestre=cu,
               motivo=mo, diaJustificados=",".join(x for x in DIAS if x in d), observaciones=s_(b.get("observaciones"))[:1000])
    if not sin_estatus:
        est = s_(b.get("estatusJustificante")) or "Revisando"
        if est not in ESTATUS:
            raise bad("Estatus no válido.")
        out["estatusJustificante"] = est
    if not one("SELECT 1 FROM alumno WHERE noControl=?", out["noControl"]):
        raise bad("El número de control no existe.")
    if not one("SELECT 1 FROM empleado WHERE idEmpleado=?", out["idEmpleado"]):
        raise bad("El ID de empleado (tutor) no existe.")
    return out


def puede_ver(s, j):
    if s["rol"] == "alumno":
        return j["noControl"] == s["noControl"]
    if s["rol"] == TUTOR:
        return j["idEmpleado"] == s["idEmpleado"]
    return True


@app.get("/api/justificantes")
def just_list():
    s = require_auth()
    where, args = [], []
    if s["rol"] == "alumno":
        where.append("j.noControl=?"); args.append(s["noControl"])
    elif s["rol"] == TUTOR:
        where.append("j.idEmpleado=?"); args.append(s["idEmpleado"])
    if s_(request.args.get("estatus")):
        where.append("j.estatusJustificante=?"); args.append(s_(request.args["estatus"]))
    if s_(request.args.get("noControl")):
        where.append("j.noControl=?"); args.append(s_(request.args["noControl"]))
    if s_(request.args.get("q")):
        where.append("(j.noControl LIKE ? OR a.nombre LIKE ? OR a.apellidoPat LIKE ? OR a.apellidoMat LIKE ?)")
        args += [f"%{s_(request.args['q'])}%"] * 4
    sql = JUST_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY j.idJustificante DESC"
    return jsonify(rows(sql, *args))


@app.get("/api/justificantes-cuenta")
def just_cuenta():
    s = require_auth()
    nc = s["noControl"] if s["rol"] == "alumno" else s_(request.args.get("noControl"))
    cu = s_(request.args.get("cuatrimestre"))
    if not nc or cu not in CUATRIMESTRES:
        return jsonify(usados=0, restantes=MAX_JUSTIFICANTES, justAnt=0, justAct=0, justRest=MAX_JUSTIFICANTES)
    u = usados(db(), nc, cu)
    rest = max(0, MAX_JUSTIFICANTES - u)
    return jsonify(usados=u, restantes=rest, justAnt=u, justAct=0, justRest=rest)


@app.get("/api/justificantes/<int:id>")
def just_get(id):
    s = require_auth()
    j = one(JUST_SELECT + " WHERE j.idJustificante=?", id)
    if not j or not puede_ver(s, j):
        raise not_found("No se encontró ningún justificante con ese ID.")
    return jsonify(j)


@app.post("/api/justificantes")
def just_create():
    s = require_auth()
    if s["rol"] == SECRETARIA:
        raise forbidden()
    raw = body()
    b = dict(raw)
    if s["rol"] == "alumno":
        b["noControl"] = s["noControl"]
    if s["rol"] == TUTOR:
        b["idEmpleado"] = s["idEmpleado"]
    j = clean_justificante(b, sin_estatus=True)
    est = s_(raw.get("estatusJustificante"))
    j["estatusJustificante"] = est if s["rol"] == DIRECTOR and est in ESTATUS else "Revisando"

    def work(con):
        u = usados(con, j["noControl"], j["cuatrimestre"])
        if u >= MAX_JUSTIFICANTES:
            raise HttpError(409, "No quedan justificantes disponibles para este alumno en este cuatrimestre.")
        r = con.execute("""INSERT INTO justificante (noControl,idEmpleado,estatusJustificante,justAnt,justRest,justAct,motivo,
                           fechaSolicitud,diaJustificados,cuatrimestre,observaciones) OUTPUT INSERTED.idJustificante
                           VALUES (?,?,?,?,?,1,?,?,?,?,?)""",
                        (j["noControl"], j["idEmpleado"], j["estatusJustificante"], u, MAX_JUSTIFICANTES - u - 1,
                         j["motivo"], date.today().isoformat(), j["diaJustificados"], j["cuatrimestre"], j["observaciones"]))
        return r.fetchone()[0]

    return jsonify(one(JUST_SELECT + " WHERE j.idJustificante=?", tx(work)))


@app.put("/api/justificantes/<int:id>")
def just_update(id):
    s = require_staff(DIRECTOR, TUTOR)
    actual = one("SELECT * FROM justificante WHERE idJustificante=?", id)
    if not actual or not puede_ver(s, actual):
        raise not_found("No se encontró ningún justificante con ese ID.")
    b = dict(body())
    if s["rol"] == TUTOR:
        if actual["estatusJustificante"] not in ("Error", "Revisando"):
            raise HttpError(403, "Este justificante ya fue resuelto y no puede modificarse.")
        b["idEmpleado"] = s["idEmpleado"]
    j = clean_justificante(b, sin_estatus=s["rol"] == TUTOR)
    if s["rol"] == TUTOR:
        j["estatusJustificante"] = "Revisando"  # se reenvía a revisión

    def work(con):
        cambia = j["noControl"] != actual["noControl"] or j["cuatrimestre"] != actual["cuatrimestre"]
        if cambia and usados(con, j["noControl"], j["cuatrimestre"], id) >= MAX_JUSTIFICANTES:
            raise HttpError(409, "No quedan justificantes disponibles para ese alumno en ese cuatrimestre.")
        con.execute("""UPDATE justificante SET noControl=?,idEmpleado=?,estatusJustificante=?,motivo=?,diaJustificados=?,
                       cuatrimestre=?,observaciones=? WHERE idJustificante=?""",
                    (j["noControl"], j["idEmpleado"], j["estatusJustificante"], j["motivo"], j["diaJustificados"],
                     j["cuatrimestre"], j["observaciones"], id))
        recalcular(con, actual["noControl"], actual["cuatrimestre"])
        if cambia:
            recalcular(con, j["noControl"], j["cuatrimestre"])

    tx(work)
    return jsonify(one(JUST_SELECT + " WHERE j.idJustificante=?", id))


@app.put("/api/justificantes/<int:id>/estatus")
def just_estatus(id):
    require_staff(DIRECTOR, SECRETARIA)
    b = body()
    est, obs = s_(b.get("estatusJustificante")), s_(b.get("observaciones"))[:1000]
    if est not in ESTATUS:
        raise bad("Estatus no válido.")
    if est == "Error" and not obs:
        raise bad("Indica en observaciones qué debe corregir el tutor.")
    if obs:
        r = db().execute("UPDATE justificante SET estatusJustificante=?, observaciones=? WHERE idJustificante=?", (est, obs, id))
    else:
        r = db().execute("UPDATE justificante SET estatusJustificante=? WHERE idJustificante=?", (est, id))
    if not r.rowcount:
        raise not_found("No se encontró ningún justificante con ese ID.")
    return jsonify(one(JUST_SELECT + " WHERE j.idJustificante=?", id))


@app.delete("/api/justificantes/<int:id>")
def just_delete(id):
    s = require_staff(DIRECTOR, TUTOR)
    actual = one("SELECT * FROM justificante WHERE idJustificante=?", id)
    if not actual or not puede_ver(s, actual):
        raise not_found("No se encontró ningún justificante con ese ID.")
    if s["rol"] == TUTOR and actual["estatusJustificante"] not in ("Error", "Revisando"):
        raise HttpError(403, "Este justificante ya fue resuelto y no puede eliminarse.")

    def work(con):
        con.execute("DELETE FROM justificante WHERE idJustificante=?", (id,))
        recalcular(con, actual["noControl"], actual["cuatrimestre"])

    tx(work)
    return jsonify(ok=True)


# ------------------------------------------------------------ interfaz
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    print(f"Justificantes UTNG en http://localhost:{port}  (BD: {DB_NAME} en {DB_SERVER})")
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=port, debug=False, threaded=True)
