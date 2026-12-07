"""Sistema de Justificantes UTNG - aplicación web en Flask con patrón MVC y SQL Server.

  models/       Modelo: conexión a SQL Server, consultas y reglas de negocio.
  templates/    Vista: plantillas Jinja2 (base.html, index.html, reporte.html).
  public/       Archivos estáticos de la interfaz (CSS, JavaScript e imágenes).
  controllers/  Controlador: rutas de Flask (Blueprints) que unen modelo y vista.
"""
import os
from datetime import timedelta

import pyodbc
from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

import config
from controllers import (alumnos_controller, auth_controller, empleados_controller, justificantes_controller,
                         tipos_controller, tutorados_controller, vistas_controller)
from models.database import close_db, connect, init_db  # noqa: F401  (connect lo usan seed_demo.py y las pruebas)
from models.errores import HttpError

init_db(reset=config.DB_RESET)

app = Flask(__name__, static_folder=os.path.join(config.BASE, "public"), static_url_path="",
            template_folder=os.path.join(config.BASE, "templates"))
# Render pone un proxy delante de la app: así Flask ve la IP real del usuario (límite de intentos de login).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config.update(
    SECRET_KEY=config.secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=100 * 1024,
)
app.teardown_appcontext(close_db)

# ---- Controladores ----
for modulo in (vistas_controller, auth_controller, alumnos_controller, tipos_controller,
               empleados_controller, tutorados_controller, justificantes_controller):
    app.register_blueprint(modulo.bp)


# ---- Errores (respuestas en JSON para la API) ----
@app.errorhandler(HttpError)
def on_http_error(e):
    return jsonify(error=e.message), e.status


@app.errorhandler(413)
def on_413(_): return jsonify(error="Solicitud demasiado grande."), 413


@app.errorhandler(404)
def on_404(_): return jsonify(error="No encontrado."), 404


@app.errorhandler(405)
def on_405(_): return jsonify(error="Método no permitido."), 405


@app.errorhandler(pyodbc.DataError)
def on_data_error(_): return jsonify(error="Algún dato es demasiado largo o no tiene el formato correcto."), 400


@app.errorhandler(Exception)
def on_error(e):
    app.logger.exception(e)
    return jsonify(error="Error interno del servidor."), 500


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
    return r


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    print(f"Justificantes UTNG en http://localhost:{port}  (BD: {config.DB_NAME} en {config.DB_SERVER})")
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=port, debug=False, threaded=True)
