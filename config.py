"""Configuración del sistema: datos de conexión (variables de entorno) y catálogos."""
import os
import re
import secrets

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")

# ---- Conexión a SQL Server (se cambia con variables de entorno) ----
DB_SERVER = os.environ.get("DB_SERVER", "localhost")          # p. ej. localhost\SQLEXPRESS
DB_NAME = os.environ.get("DB_NAME", "JustificantesUTNG")
DB_USER = os.environ.get("DB_USER", "")                        # vacío = autenticación de Windows
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
DB_DRIVER = os.environ.get("DB_DRIVER", "")                    # vacío = se detecta solo
# En el hosting la base ya se crea desde su panel: DB_CREAR=0 evita intentar crearla.
DB_CREAR = os.environ.get("DB_CREAR", "1") == "1"
DB_RESET = os.environ.get("DB_RESET") == "1"                   # solo para las pruebas automáticas

# ---- Reglas y catálogos del sistema ----
MAX_JUSTIFICANTES = 3  # por alumno y cuatrimestre
CUATRIMESTRES = ["Enero-Abril", "Mayo-Agosto", "Septiembre-Diciembre"]
MOTIVOS = ["Salud", "Personales", "Académicos"]
ESTATUS = ["Revisando", "Validado", "Rechazado", "Error"]
DIAS = ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes"]
DIRECTOR, SECRETARIA, TUTOR = 10, 11, 12
ROL_NOMBRE = {DIRECTOR: "Director(a)", SECRETARIA: "Secretaría", TUTOR: "Tutor(a)", "alumno": "Alumno"}

if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", DB_NAME):
    raise SystemExit("DB_NAME solo puede tener letras, números y guion bajo.")
os.makedirs(DATA_DIR, exist_ok=True)


def secret_key():
    """Llave para firmar las cookies de sesión (variable SECRET_KEY o archivo local data/secret.key)."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(DATA_DIR, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    return open(path).read().strip()
