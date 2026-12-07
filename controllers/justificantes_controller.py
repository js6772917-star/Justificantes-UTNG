"""Controlador de justificantes: aplica los permisos de cada rol y usa el modelo."""
from flask import Blueprint, jsonify, request

import config
from controllers.sesion import body, puede_ver, require_auth, require_staff
from models import justificante_model as modelo
from models.errores import HttpError, bad, forbidden, not_found, s_

bp = Blueprint("justificantes", __name__, url_prefix="/api")


@bp.get("/justificantes")
def listar():
    s = require_auth()
    nc_param = s_(request.args.get("noControl"))
    filtros = dict(estatus=s_(request.args.get("estatus")) or None, texto=s_(request.args.get("q")) or None,
                   noControl=nc_param or None)
    if s["rol"] == "alumno":
        if nc_param and nc_param != s["noControl"]:
            return jsonify([])
        filtros["noControl"] = s["noControl"]
    elif s["rol"] == config.TUTOR:
        filtros["idEmpleado"] = s["idEmpleado"]
    return jsonify(modelo.listar(**filtros))


@bp.get("/justificantes-cuenta")
def cuenta():
    s = require_auth()
    nc = s["noControl"] if s["rol"] == "alumno" else s_(request.args.get("noControl"))
    return jsonify(modelo.cuenta(nc, s_(request.args.get("cuatrimestre"))))


@bp.get("/justificantes/<int:id>")
def obtener(id):
    s = require_auth()
    j = modelo.buscar(id)
    if not j or not puede_ver(s, j):
        raise not_found("No se encontró ningún justificante con ese ID.")
    return jsonify(j)


@bp.post("/justificantes")
def crear():
    s = require_auth()
    if s["rol"] == config.SECRETARIA:
        raise forbidden()
    raw = body()
    b = dict(raw)
    if s["rol"] == "alumno":
        b["noControl"] = s["noControl"]
    if s["rol"] == config.TUTOR:
        b["idEmpleado"] = s["idEmpleado"]
    j = modelo.limpiar(b, sin_estatus=True)
    est = s_(raw.get("estatusJustificante"))
    j["estatusJustificante"] = est if s["rol"] == config.DIRECTOR and est in config.ESTATUS else "Revisando"
    return jsonify(modelo.crear(j))


@bp.put("/justificantes/<int:id>")
def actualizar(id):
    s = require_staff(config.DIRECTOR, config.TUTOR)
    actual = modelo.buscar_simple(id)
    if not actual or not puede_ver(s, actual):
        raise not_found("No se encontró ningún justificante con ese ID.")
    b = dict(body())
    if s["rol"] == config.TUTOR:
        if actual["estatusJustificante"] not in ("Error", "Revisando"):
            raise HttpError(403, "Este justificante ya fue resuelto y no puede modificarse.")
        b["idEmpleado"] = s["idEmpleado"]
    j = modelo.limpiar(b, sin_estatus=s["rol"] == config.TUTOR)
    if s["rol"] == config.TUTOR:
        j["estatusJustificante"] = "Revisando"  # se reenvía a revisión
    return jsonify(modelo.actualizar(id, actual, j))


@bp.put("/justificantes/<int:id>/estatus")
def cambiar_estatus(id):
    require_staff(config.DIRECTOR, config.SECRETARIA)
    b = body()
    est, obs = s_(b.get("estatusJustificante")), s_(b.get("observaciones"))[:1000]
    if est not in config.ESTATUS:
        raise bad("Estatus no válido.")
    if est == "Error" and not obs:
        raise bad("Indica en observaciones qué debe corregir el tutor.")
    return jsonify(modelo.cambiar_estatus(id, est, obs))


@bp.delete("/justificantes/<int:id>")
def eliminar(id):
    s = require_staff(config.DIRECTOR, config.TUTOR)
    actual = modelo.buscar_simple(id)
    if not actual or not puede_ver(s, actual):
        raise not_found("No se encontró ningún justificante con ese ID.")
    if s["rol"] == config.TUTOR and actual["estatusJustificante"] not in ("Error", "Revisando"):
        raise HttpError(403, "Este justificante ya fue resuelto y no puede eliminarse.")
    modelo.eliminar(id, actual)
    return jsonify(ok=True)
