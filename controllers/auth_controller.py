"""Controlador de inicio y cierre de sesión."""
from flask import Blueprint, jsonify, session

import config
from controllers.sesion import body, check_login_rate, cur, require_auth, start_session
from models import alumno_model, empleado_model
from models.errores import HttpError, bad, required, s_

bp = Blueprint("auth", __name__, url_prefix="/api")


@bp.post("/login")
def login():
    fail = check_login_rate()
    b = body()
    required(b, {"usuario": "el usuario", "contrasena": "la contraseña"})
    e = empleado_model.autenticar(b["usuario"], b["contrasena"])
    if not e:
        fail()
        raise HttpError(401, "Usuario o contraseña incorrectos.")
    if e["idTipoEmpleado"] not in (config.DIRECTOR, config.SECRETARIA, config.TUTOR):
        raise HttpError(403, "No pertenece a ningún módulo.")
    nombre = f"{e['nombre']} {e['apellidoPat']}"
    start_session(rol=e["idTipoEmpleado"], idEmpleado=e["idEmpleado"], nombre=nombre)
    return jsonify(rol=e["idTipoEmpleado"], nombre=nombre, idEmpleado=e["idEmpleado"])


@bp.post("/login-alumno")
def login_alumno():
    fail = check_login_rate()
    nc = s_(body().get("noControl"))
    if not nc:
        raise bad("Por favor ingresa un número de control.")
    a = alumno_model.buscar(nc)
    if not a:
        fail()
        raise HttpError(401, "El número de control no está registrado.")
    nombre = f"{a['nombre']} {a['apellidoPat']}"
    start_session(rol="alumno", noControl=a["noControl"], nombre=nombre)
    return jsonify(rol="alumno", nombre=nombre, noControl=a["noControl"])


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.get("/me")
def me():
    s = cur()
    if not s:
        return jsonify(autenticado=False)
    return jsonify(autenticado=True, rol=s["rol"], nombre=s["nombre"],
                   idEmpleado=s.get("idEmpleado"), noControl=s.get("noControl"))


@bp.get("/catalogos")
def catalogos():
    require_auth()
    return jsonify(cuatrimestres=config.CUATRIMESTRES, motivos=config.MOTIVOS, estatus=config.ESTATUS,
                   dias=config.DIAS, maxJustificantes=config.MAX_JUSTIFICANTES)
