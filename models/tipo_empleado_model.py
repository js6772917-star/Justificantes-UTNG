"""Modelo de la tabla tipoempleado."""
import pyodbc

from models.database import db, integrity, one, rows
from models.errores import not_found, required, s_, to_int


def limpiar(b):
    required(b, {"idTipoEmpleado": "Clave", "area": "Área", "cargo": "Cargo"})
    return dict(idTipoEmpleado=to_int(b["idTipoEmpleado"], "La clave"), area=s_(b["area"]), cargo=s_(b["cargo"]))


def listar():
    return rows("SELECT * FROM tipoempleado ORDER BY idTipoEmpleado")


def existe(id_tipo):
    return one("SELECT 1 FROM tipoempleado WHERE idTipoEmpleado=?", id_tipo) is not None


def crear(b):
    t = limpiar(b)
    try:
        db().execute("INSERT INTO tipoempleado (idTipoEmpleado,area,cargo) VALUES (?,?,?)",
                     (t["idTipoEmpleado"], t["area"], t["cargo"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return t


def actualizar(id_tipo, b):
    t = limpiar({**b, "idTipoEmpleado": id_tipo})
    r = db().execute("UPDATE tipoempleado SET area=?,cargo=? WHERE idTipoEmpleado=?",
                     (t["area"], t["cargo"], t["idTipoEmpleado"]))
    if not r.rowcount:
        raise not_found("No se encontró ese tipo de empleado.")
    return t


def eliminar(id_tipo):
    try:
        r = db().execute("DELETE FROM tipoempleado WHERE idTipoEmpleado=?", (id_tipo,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: hay empleados con este tipo.")
    if not r.rowcount:
        raise not_found("No se encontró ese tipo de empleado.")
