"""Modelo: conexión a SQL Server, creación de tablas y funciones comunes para consultar."""
import time
from datetime import date, datetime

import pyodbc
from flask import g
from werkzeug.security import generate_password_hash

import config
from models.errores import HttpError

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


# ------------------------------------------------------------ conexión
def odbc_driver():
    if config.DB_DRIVER:
        return config.DB_DRIVER
    instalados = pyodbc.drivers()
    # "SQL Server" viene incluido en Windows; los otros dos son los drivers nuevos de Microsoft.
    for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"):
        if d in instalados:
            return d
    raise SystemExit("No hay un driver ODBC de SQL Server instalado. Instala 'ODBC Driver 18 for SQL Server'.")


def conn_str(database):
    driver = odbc_driver()
    partes = [f"DRIVER={{{driver}}}", f"SERVER={config.DB_SERVER}", f"DATABASE={database}"]
    if config.DB_USER:
        partes += [f"UID={config.DB_USER}", f"PWD={config.DB_PASSWORD}"]
    else:
        partes.append("Trusted_Connection=yes")
    if driver != "SQL Server":
        partes += ["TrustServerCertificate=yes", "MARS_Connection=yes"]
    return ";".join(partes) + ";"


def connect(database=None):
    return pyodbc.connect(conn_str(database or config.DB_NAME), autocommit=True, timeout=10)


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
    """Crea la base (si se permite), las tablas y los datos iniciales."""
    # 1) Crea la base de datos si no existe (conectándose a master). En el hosting se omite (DB_CREAR=0).
    if config.DB_CREAR:
        m = connect_con_reintentos("master")
        if reset and config.DB_NAME.endswith("_test"):  # solo para las pruebas automáticas
            m.execute(f"IF DB_ID('{config.DB_NAME}') IS NOT NULL BEGIN "
                      f"ALTER DATABASE [{config.DB_NAME}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                      f"DROP DATABASE [{config.DB_NAME}]; END")
        m.execute(f"IF DB_ID('{config.DB_NAME}') IS NULL CREATE DATABASE [{config.DB_NAME}]")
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


# ------------------------------------------------------------ una conexión por petición
def db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


# ------------------------------------------------------------ ayudas para consultar
def valor(v):
    # Las fechas de SQL Server se mandan como texto ("2026-11-24", "2026-11-24 07:30:00").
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
