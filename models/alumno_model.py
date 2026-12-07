"""Modelo de la tabla alumno."""
import re

import pyodbc

from models.database import db, integrity, one, rows
from models.errores import bad, not_found, required, s_


def limpiar(b):
    required(b, {"noControl": "Número de Control", "nombre": "Nombres", "apellidoPat": "Apellido paterno",
                 "apellidoMat": "Apellido materno"})
    tel = s_(b.get("telefono"))
    if tel and not re.fullmatch(r"[0-9 +()\-]{7,15}", tel):
        raise bad("El teléfono no es válido.")
    return dict(noControl=s_(b["noControl"]), nombre=s_(b["nombre"]), apellidoPat=s_(b["apellidoPat"]),
                apellidoMat=s_(b["apellidoMat"]), telefono=tel)


def listar(texto=""):
    q = f"%{s_(texto)}%"
    return rows("""SELECT * FROM alumno WHERE noControl LIKE ? OR nombre LIKE ? OR apellidoPat LIKE ?
                   OR apellidoMat LIKE ? ORDER BY noControl""", q, q, q, q)


def buscar(nc):
    return one("SELECT * FROM alumno WHERE noControl=?", nc)


def obtener(nc):
    a = buscar(nc)
    if not a:
        raise not_found("No se encontró ningún alumno con ese número de control.")
    return a


def crear(b):
    a = limpiar(b)
    try:
        db().execute("INSERT INTO alumno (noControl,nombre,apellidoPat,apellidoMat,telefono) VALUES (?,?,?,?,?)",
                     (a["noControl"], a["nombre"], a["apellidoPat"], a["apellidoMat"], a["telefono"]))
    except pyodbc.IntegrityError as e:
        raise integrity(e)
    return a


def actualizar(nc, b):
    a = limpiar({**b, "noControl": nc})
    r = db().execute("UPDATE alumno SET nombre=?,apellidoPat=?,apellidoMat=?,telefono=? WHERE noControl=?",
                     (a["nombre"], a["apellidoPat"], a["apellidoMat"], a["telefono"], a["noControl"]))
    if not r.rowcount:
        raise not_found("No se encontró ningún alumno con ese número de control.")
    return a


def eliminar(nc):
    try:
        r = db().execute("DELETE FROM alumno WHERE noControl=?", (nc,))
    except pyodbc.IntegrityError as e:
        raise integrity(e, "No se puede eliminar: el alumno tiene justificantes registrados.")
    if not r.rowcount:
        raise not_found("No se encontró ningún alumno con ese número de control.")
