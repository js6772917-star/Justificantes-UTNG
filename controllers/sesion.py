"""Ayudas de los controladores: sesión, permisos y lectura del JSON de la petición."""
import time

from flask import request, session

import config
from models.errores import HttpError, bad, forbidden


def cur():
    return session if session.get("rol") is not None else None


def require_auth():
    s = cur()
    if not s:
        raise HttpError(401, "Inicia sesión.")
    return s


def require_staff(*roles):
    s = require_auth()
    if s["rol"] == "alumno" or (roles and s["rol"] not in roles):
        raise forbidden()
    return s


_attempts = {}


def check_login_rate():
    ip = request.remote_addr or "?"
    now = time.time()
    a = [t for t in _attempts.get(ip, []) if now - t < 600]
    _attempts[ip] = a
    if len(a) >= 10:
        raise HttpError(429, "Demasiados intentos. Espera unos minutos.")
    return lambda: a.append(now)


def start_session(**data):
    session.clear()
    session.permanent = True
    session.update(data)


def body():
    if not (request.content_type or "").startswith("application/json"):
        raise HttpError(415, "Se esperaba JSON.")
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise bad("JSON no válido.")
    return data


def puede_ver(s, j):
    """Un alumno solo ve sus justificantes y un tutor solo los suyos."""
    if s["rol"] == "alumno":
        return j["noControl"] == s["noControl"]
    if s["rol"] == config.TUTOR:
        return j["idEmpleado"] == s["idEmpleado"]
    return True
