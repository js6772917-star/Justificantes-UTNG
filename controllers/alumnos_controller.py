"""Controlador de alumnos."""
from flask import Blueprint, jsonify, request

import config
from controllers.sesion import body, require_staff
from models import alumno_model

bp = Blueprint("alumnos", __name__, url_prefix="/api/alumnos")


@bp.get("")
def listar():
    require_staff(config.DIRECTOR, config.TUTOR)
    return jsonify(alumno_model.listar(request.args.get("q")))


@bp.get("/<nc>")
def obtener(nc):
    require_staff(config.DIRECTOR, config.TUTOR)
    return jsonify(alumno_model.obtener(nc))


@bp.post("")
def crear():
    require_staff(config.DIRECTOR, config.TUTOR)
    return jsonify(alumno_model.crear(body()))


@bp.put("/<nc>")
def actualizar(nc):
    require_staff(config.DIRECTOR, config.TUTOR)
    return jsonify(alumno_model.actualizar(nc, body()))


@bp.delete("/<nc>")
def eliminar(nc):
    require_staff(config.DIRECTOR, config.TUTOR)
    alumno_model.eliminar(nc)
    return jsonify(ok=True)
