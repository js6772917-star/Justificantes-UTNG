"""Controlador de tipos de empleado (solo dirección)."""
from flask import Blueprint, jsonify

import config
from controllers.sesion import body, require_staff
from models import tipo_empleado_model

bp = Blueprint("tipos", __name__, url_prefix="/api/tipos")


@bp.get("")
def listar():
    require_staff(config.DIRECTOR)
    return jsonify(tipo_empleado_model.listar())


@bp.post("")
def crear():
    require_staff(config.DIRECTOR)
    return jsonify(tipo_empleado_model.crear(body()))


@bp.put("/<id>")
def actualizar(id):
    require_staff(config.DIRECTOR)
    return jsonify(tipo_empleado_model.actualizar(id, body()))


@bp.delete("/<int:id>")
def eliminar(id):
    require_staff(config.DIRECTOR)
    tipo_empleado_model.eliminar(id)
    return jsonify(ok=True)
