"""Controlador de las vistas: arma los datos y los manda a las plantillas Jinja2 (carpeta templates)."""
from datetime import datetime, timedelta, timezone

from flask import Blueprint, redirect, render_template, request

import config
from controllers.sesion import cur
from models import justificante_model
from models.errores import s_

bp = Blueprint("vistas", __name__)
HORA_MEXICO = timezone(timedelta(hours=-6), "CST")  # el servidor de Render usa hora UTC


@bp.get("/")
def inicio():
    # La plantilla index.html (Jinja2) carga la interfaz del sistema.
    return render_template("index.html", titulo="Justificantes UTNG")


@bp.get("/reporte")
def reporte():
    """Reporte de justificantes generado en el servidor con Jinja2 (Modelo -> Controlador -> Vista)."""
    s = cur()
    if not s or s["rol"] == "alumno":
        return redirect("/#/login")
    estatus = s_(request.args.get("estatus"))
    texto = s_(request.args.get("q"))
    filtros = dict(estatus=estatus if estatus in config.ESTATUS else None, texto=texto or None)
    if s["rol"] == config.TUTOR:
        filtros["idEmpleado"] = s["idEmpleado"]  # el tutor solo ve los suyos
    lista = justificante_model.listar(**filtros)
    return render_template(
        "reporte.html",
        titulo="Reporte de justificantes",
        usuario=s["nombre"],
        rol=config.ROL_NOMBRE.get(s["rol"], ""),
        justificantes=lista,
        resumen=justificante_model.resumen_por_estatus(lista),
        estatus_lista=config.ESTATUS,
        estatus_sel=filtros["estatus"] or "",
        texto=texto,
        generado=datetime.now(HORA_MEXICO).strftime("%d/%m/%Y %H:%M"),
    )
