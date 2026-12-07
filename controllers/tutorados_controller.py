"""Controlador de tutorados (grupos de cada tutor)."""
from flask import Blueprint, jsonify, request

import config
from controllers.sesion import body, require_staff
from models import tutorado_model
from models.errores import s_

bp = Blueprint("tutorados", __name__, url_prefix="/api/tutorados")


@bp.get("")
def listar():
    s = require_staff(config.DIRECTOR, config.TUTOR)
    ide = s_(request.args.get("idEmpleado"))
    if s["rol"] == config.TUTOR:
        ide = str(s["idEmpleado"])
    return jsonify(tutorado_model.listar(ide or None))


@bp.post("")
def crear():
    require_staff(config.DIRECTOR)
    return jsonify(tutorado_model.crear(body()))


@bp.put("/<int:id>/<grupo>")
def actualizar(id, grupo):
    require_staff(config.DIRECTOR)
    return jsonify(tutorado_model.actualizar(id, grupo, body()))


@bp.delete("/<int:id>/<grupo>")
def eliminar(id, grupo):
    require_staff(config.DIRECTOR)
    tutorado_model.eliminar(id, grupo)
    return jsonify(ok=True)
