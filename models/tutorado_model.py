"""Modelo de la tabla tutorado (grupos asignados a cada tutor)."""
import pyodbc

import config
from models import empleado_model
from models.database import db, integrity, rows
from models.errores import bad, not_found, required, s_, to_int

BASE = ("SELECT t.*, e.nombre AS tutorNombre, e.apellidoPat AS tutorApellidoPat FROM tutorado t "
        "JOIN empleado e ON e.idEmpleado=t.idEmpleado")


def limpiar(b):
    required(b, {"idEmpleado": "el ID del tutor", "grupo": "el grupo", "cuatrimestre": "el cuatrimestre"})
    ide = to_int(b["idEmpleado"], "El ID del tutor")
    tipo = empleado_model.tipo_de(ide)
    if tipo is None:
        raise bad("El empleado no existe.")
    if tipo != config.TUTOR:
        raise bad("El empleado indicado no es tutor.")
    return dict(idEmpleado=ide, grupo=s_(b["grupo"]).upper(), cuatrimestre=s_(b["cuatrimestre"]))


def listar(id_empleado=None):
    if id_empleado:
        return rows(BASE + " WHERE t.idEmpleado=? ORDER BY t.grupo", to_int(id_empleado, "El ID"))
    return rows(BASE + " ORDER BY t.idEmpleado, t.grupo")


def crear(b):
    t = limpiar(b)
    try:
        db().execute("INSERT INTO tutorado (idEmpleado,grupo,cuatrimestre) VALUES (?,?,?)",
                     (t["idEmpleado"], t["grupo"], t["cuatrimestre"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return t


def actualizar(id_empleado, grupo, b):
    t = limpiar({**b, "idEmpleado": id_empleado})
    try:
        r = db().execute("UPDATE tutorado SET grupo=?, cuatrimestre=? WHERE idEmpleado=? AND grupo=?",
                         (t["grupo"], t["cuatrimestre"], id_empleado, grupo))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    if not r.rowcount:
        raise not_found("No se encontró ese grupo para el tutor.")
    return t


def eliminar(id_empleado, grupo):
    if not db().execute("DELETE FROM tutorado WHERE idEmpleado=? AND grupo=?", (id_empleado, grupo)).rowcount:
        raise not_found("No se encontró ese grupo para el tutor.")
