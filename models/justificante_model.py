"""Modelo de la tabla justificante: consultas, reglas (máximo 3 por cuatrimestre) y contadores."""
from datetime import date

import config
from models import alumno_model
from models.database import db, one, rows, tx
from models.errores import HttpError, bad, not_found, required, s_, to_int

JUST_SELECT = """
  SELECT j.*, a.nombre AS alumnoNombre, a.apellidoPat AS alumnoApellidoPat, a.apellidoMat AS alumnoApellidoMat,
         a.telefono AS alumnoTelefono, e.nombre AS tutorNombre, e.apellidoPat AS tutorApellidoPat
  FROM justificante j
  JOIN alumno a ON a.noControl = j.noControl
  JOIN empleado e ON e.idEmpleado = j.idEmpleado"""


def usados(con, nc, cu, excluir=0):
    # UPDLOCK/HOLDLOCK: dentro de una transacción evita que dos solicitudes a la vez pasen el límite de 3.
    return con.execute("SELECT COUNT(*) FROM justificante WITH (UPDLOCK, HOLDLOCK) "
                       "WHERE noControl=? AND cuatrimestre=? AND idJustificante<>?",
                       (nc, cu, excluir)).fetchone()[0]


def recalcular(con, nc, cu):
    ids = [r[0] for r in con.execute("SELECT idJustificante FROM justificante WHERE noControl=? AND cuatrimestre=? "
                                     "ORDER BY idJustificante", (nc, cu))]
    for i, jid in enumerate(ids):
        con.execute("UPDATE justificante SET justAnt=?, justAct=1, justRest=? WHERE idJustificante=?",
                    (i, max(0, config.MAX_JUSTIFICANTES - (i + 1)), jid))


def limpiar(b, sin_estatus=False):
    required(b, {"noControl": "el número de control", "idEmpleado": "el tutor", "cuatrimestre": "el cuatrimestre",
                 "motivo": "el motivo"})
    cu, mo = s_(b["cuatrimestre"]), s_(b["motivo"])
    if cu not in config.CUATRIMESTRES:
        raise bad("Selecciona un cuatrimestre válido.")
    if mo not in config.MOTIVOS:
        raise bad("Selecciona un motivo válido.")
    d = b.get("diaJustificados")
    d = d if isinstance(d, list) else s_(d).split(",")
    d = [s_(x) for x in d if s_(x)]
    if not d:
        raise bad("Selecciona al menos un día justificado.")
    if any(x not in config.DIAS for x in d):
        raise bad("Día no válido.")
    out = dict(noControl=s_(b["noControl"]), idEmpleado=to_int(b["idEmpleado"], "El tutor"), cuatrimestre=cu,
               motivo=mo, diaJustificados=",".join(x for x in config.DIAS if x in d),
               observaciones=s_(b.get("observaciones"))[:1000])
    if not sin_estatus:
        est = s_(b.get("estatusJustificante")) or "Revisando"
        if est not in config.ESTATUS:
            raise bad("Estatus no válido.")
        out["estatusJustificante"] = est
    if not alumno_model.buscar(out["noControl"]):
        raise bad("El número de control no existe.")
    if not one("SELECT 1 FROM empleado WHERE idEmpleado=?", out["idEmpleado"]):
        raise bad("El ID de empleado (tutor) no existe.")
    return out


def listar(noControl=None, idEmpleado=None, estatus=None, texto=None):
    """Lista los justificantes con filtros opcionales (los usa la API y la vista del reporte)."""
    where, args = [], []
    if noControl:
        where.append("j.noControl=?"); args.append(noControl)
    if idEmpleado:
        where.append("j.idEmpleado=?"); args.append(idEmpleado)
    if estatus:
        where.append("j.estatusJustificante=?"); args.append(estatus)
    if texto:
        where.append("(j.noControl LIKE ? OR a.nombre LIKE ? OR a.apellidoPat LIKE ? OR a.apellidoMat LIKE ?)")
        args += [f"%{texto}%"] * 4
    sql = JUST_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY j.idJustificante DESC"
    return rows(sql, *args)


def buscar(id_just):
    return one(JUST_SELECT + " WHERE j.idJustificante=?", id_just)


def buscar_simple(id_just):
    return one("SELECT * FROM justificante WHERE idJustificante=?", id_just)


def cuenta(nc, cu):
    if not nc or cu not in config.CUATRIMESTRES:
        return dict(usados=0, restantes=config.MAX_JUSTIFICANTES, justAnt=0, justAct=0,
                    justRest=config.MAX_JUSTIFICANTES)
    u = usados(db(), nc, cu)
    rest = max(0, config.MAX_JUSTIFICANTES - u)
    return dict(usados=u, restantes=rest, justAnt=u, justAct=0, justRest=rest)


def crear(j):
    """Guarda un justificante ya validado (j viene de limpiar() con su estatus)."""
    def work(con):
        u = usados(con, j["noControl"], j["cuatrimestre"])
        if u >= config.MAX_JUSTIFICANTES:
            raise HttpError(409, "No quedan justificantes disponibles para este alumno en este cuatrimestre.")
        r = con.execute("""INSERT INTO justificante (noControl,idEmpleado,estatusJustificante,justAnt,justRest,justAct,motivo,
                           fechaSolicitud,diaJustificados,cuatrimestre,observaciones) OUTPUT INSERTED.idJustificante
                           VALUES (?,?,?,?,?,1,?,?,?,?,?)""",
                        (j["noControl"], j["idEmpleado"], j["estatusJustificante"], u, config.MAX_JUSTIFICANTES - u - 1,
                         j["motivo"], date.today().isoformat(), j["diaJustificados"], j["cuatrimestre"],
                         j["observaciones"]))
        return r.fetchone()[0]

    return buscar(tx(work))


def actualizar(id_just, actual, j):
    def work(con):
        cambia = j["noControl"] != actual["noControl"] or j["cuatrimestre"] != actual["cuatrimestre"]
        if cambia and usados(con, j["noControl"], j["cuatrimestre"], id_just) >= config.MAX_JUSTIFICANTES:
            raise HttpError(409, "No quedan justificantes disponibles para ese alumno en ese cuatrimestre.")
        con.execute("""UPDATE justificante SET noControl=?,idEmpleado=?,estatusJustificante=?,motivo=?,diaJustificados=?,
                       cuatrimestre=?,observaciones=? WHERE idJustificante=?""",
                    (j["noControl"], j["idEmpleado"], j["estatusJustificante"], j["motivo"], j["diaJustificados"],
                     j["cuatrimestre"], j["observaciones"], id_just))
        recalcular(con, actual["noControl"], actual["cuatrimestre"])
        if cambia:
            recalcular(con, j["noControl"], j["cuatrimestre"])

    tx(work)
    return buscar(id_just)


def cambiar_estatus(id_just, est, obs):
    if obs:
        r = db().execute("UPDATE justificante SET estatusJustificante=?, observaciones=? WHERE idJustificante=?",
                         (est, obs, id_just))
    else:
        r = db().execute("UPDATE justificante SET estatusJustificante=? WHERE idJustificante=?", (est, id_just))
    if not r.rowcount:
        raise not_found("No se encontró ningún justificante con ese ID.")
    return buscar(id_just)


def eliminar(id_just, actual):
    def work(con):
        con.execute("DELETE FROM justificante WHERE idJustificante=?", (id_just,))
        recalcular(con, actual["noControl"], actual["cuatrimestre"])

    tx(work)


def resumen_por_estatus(lista):
    """Cuántos justificantes hay de cada estatus (para el reporte)."""
    return {e: sum(1 for j in lista if j["estatusJustificante"] == e) for e in config.ESTATUS}
