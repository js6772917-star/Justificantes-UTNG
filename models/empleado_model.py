"""Modelo de la tabla empleado (nunca se devuelve la contraseña)."""
import pyodbc
from werkzeug.security import check_password_hash, generate_password_hash

import config
from models import tipo_empleado_model
from models.database import db, integrity, now_stamp, one, rows
from models.errores import HttpError, bad, not_found, required, s_, to_int

EMP_COLS = "idEmpleado,nombre,apellidoPat,apellidoMat,extensionTel,fechaRegistro,fechaUltimoAcc,nombreUsuario,idTipoEmpleado"


def limpiar(b, creando):
    required(b, {"nombre": "Nombre", "apellidoPat": "Apellido Paterno", "apellidoMat": "Apellido Materno",
                 "extensionTel": "Extensión de Teléfono", "nombreUsuario": "Nombre de Usuario",
                 "idTipoEmpleado": "Tipo de Empleado"})
    pwd = s_(b.get("contrasena"))
    if creando and not pwd:
        raise bad("Ingresar Contraseña.")
    if pwd and len(pwd) < 6:
        raise bad("La contraseña debe tener al menos 6 caracteres.")
    tipo = to_int(b["idTipoEmpleado"], "El tipo de empleado")
    if not tipo_empleado_model.existe(tipo):
        raise bad("El tipo de empleado no existe.")
    return dict(nombre=s_(b["nombre"]), apellidoPat=s_(b["apellidoPat"]), apellidoMat=s_(b["apellidoMat"]),
                extensionTel=to_int(b["extensionTel"], "La extensión"), nombreUsuario=s_(b["nombreUsuario"]),
                contrasena=pwd, idTipoEmpleado=tipo)


def autenticar(usuario, contrasena):
    """Devuelve el empleado si el usuario y la contraseña son correctos; si no, None."""
    e = one("SELECT * FROM empleado WHERE nombreUsuario=?", s_(usuario))
    if not e or not check_password_hash(e["contrasena"], str(contrasena)):
        return None
    db().execute("UPDATE empleado SET fechaUltimoAcc=? WHERE idEmpleado=?", (now_stamp(), e["idEmpleado"]))
    return e


def tutores():
    return rows("SELECT idEmpleado,nombre,apellidoPat,apellidoMat FROM empleado "
                "WHERE idTipoEmpleado=? ORDER BY nombre", config.TUTOR)


def listar():
    return rows(f"SELECT {EMP_COLS} FROM empleado ORDER BY idEmpleado")


def tipo_de(id_empleado):
    e = one("SELECT idTipoEmpleado FROM empleado WHERE idEmpleado=?", id_empleado)
    return e["idTipoEmpleado"] if e else None


def obtener(id_empleado):
    e = one(f"SELECT {EMP_COLS} FROM empleado WHERE idEmpleado=?", id_empleado)
    if not e:
        raise not_found("No se encontró ningún empleado con ese ID.")
    return e


def crear(b):
    e = limpiar(b, True)
    n = now_stamp()
    try:
        r = db().execute("""INSERT INTO empleado (nombre,apellidoPat,apellidoMat,extensionTel,fechaRegistro,fechaUltimoAcc,
                            nombreUsuario,contrasena,idTipoEmpleado) OUTPUT INSERTED.idEmpleado
                            VALUES (?,?,?,?,?,?,?,?,?)""",
                         (e["nombre"], e["apellidoPat"], e["apellidoMat"], e["extensionTel"], n, n,
                          e["nombreUsuario"], generate_password_hash(e["contrasena"]), e["idTipoEmpleado"]))
    except pyodbc.IntegrityError:
        raise HttpError(409, "Ese nombre de usuario ya está en uso.")
    return r.fetchone()[0]


def actualizar(id_empleado, b):
    e = limpiar(b, False)
    try:
        r = db().execute("UPDATE empleado SET nombre=?,apellidoPat=?,apellidoMat=?,extensionTel=?,nombreUsuario=?,"
                         "idTipoEmpleado=? WHERE idEmpleado=?",
                         (e["nombre"], e["apellidoPat"], e["apellidoMat"], e["extensionTel"], e["nombreUsuario"],
                          e["idTipoEmpleado"], id_empleado))
    except pyodbc.IntegrityError:
        raise HttpError(409, "Ese nombre de usuario ya está en uso.")
    if not r.rowcount:
        raise not_found("No se encontró ningún empleado con ese ID.")
    if e["contrasena"]:
        db().execute("UPDATE empleado SET contrasena=? WHERE idEmpleado=?",
                     (generate_password_hash(e["contrasena"]), id_empleado))


def eliminar(id_empleado):
    try:
        r = db().execute("DELETE FROM empleado WHERE idEmpleado=?", (id_empleado,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: el empleado tiene justificantes asociados.")
    if not r.rowcount:
        raise not_found("No se encontró ningún empleado con ese ID.")
