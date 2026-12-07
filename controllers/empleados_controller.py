"""Controlador de empleados y tutores."""
from flask import Blueprint, jsonify

import config
from controllers.sesion import body, require_auth, require_staff
from models import empleado_model
from models.errores import bad

bp = Blueprint("empleados", __name__, url_prefix="/api")


@bp.get("/tutores")
def tutores():
    require_auth()
    return jsonify(empleado_model.tutores())


@bp.get("/empleados")
def listar():
    require_staff(config.DIRECTOR)
    return jsonify(empleado_model.listar())


@bp.get("/empleados/<int:id>")
def obtener(id):
    require_staff(config.DIRECTOR)
    return jsonify(empleado_model.obtener(id))


@bp.post("/empleados")
def crear():
    require_staff(config.DIRECTOR)
    return jsonify(idEmpleado=empleado_model.crear(body()))


@bp.put("/empleados/<int:id>")
def actualizar(id):
    require_staff(config.DIRECTOR)
    empleado_model.actualizar(id, body())
    return jsonify(ok=True)


@bp.delete("/empleados/<int:id>")
def eliminar(id):
    s = require_staff(config.DIRECTOR)
    if s.get("idEmpleado") == id:
        raise bad("No puedes eliminar tu propia cuenta.")
    empleado_model.eliminar(id)
    return jsonify(ok=True)
