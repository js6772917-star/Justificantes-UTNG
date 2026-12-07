"""Pruebas de la API con el cliente de pruebas de Flask:  python -m pytest -q   o   python test/test_api.py"""
import os, sys
# Usa una base de datos aparte en SQL Server (se borra y se vuelve a crear en cada corrida; no toca la tuya).
os.environ["DB_NAME"] = "JustificantesUTNG_test"
os.environ["DB_RESET"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as A  # noqa: E402

fails = 0
def check(name, cond, extra=""):
    global fails
    if not cond:
        fails += 1; print("FALLA:", name, extra)

def client(): return A.app.test_client()
def call(c, m, u, b=None):
    r = getattr(c, m.lower())(u, json=b) if b is not None else getattr(c, m.lower())(u)
    return r.status_code, r.get_json()

A.connect().execute("INSERT INTO alumno (noControl,nombre,apellidoPat,apellidoMat,telefono) "
                    "VALUES (N'1224100829',N'Matías',N'Solís',N'Torres',N'4671274902')")
anon = client()
check("anon bloqueado", call(anon, "GET", "/api/justificantes")[0] == 401)
check("login malo", call(anon, "POST", "/api/login", {"usuario": "director", "contrasena": "x"})[0] == 401)
d = client(); st, l = call(d, "POST", "/api/login", {"usuario": "director", "contrasena": "director123"})
check("login director", st == 200 and l["rol"] == 10)
emps = call(d, "GET", "/api/empleados")[1]
check("sin contraseña", "contrasena" not in emps[0])
tid = next(e["idEmpleado"] for e in emps if e["nombreUsuario"] == "tutor")
nc = "9990000001"
check("crear alumno", call(d, "POST", "/api/alumnos", dict(noControl=nc, nombre="P", apellidoPat="A", apellidoMat="B", telefono="4611234567"))[0] == 200)
check("alumno duplicado", call(d, "POST", "/api/alumnos", dict(noControl=nc, nombre="P", apellidoPat="A", apellidoMat="B"))[0] == 409)
mk = lambda: call(d, "POST", "/api/justificantes", dict(noControl=nc, idEmpleado=tid, cuatrimestre="Enero-Abril", motivo="Salud", diaJustificados=["Lunes", "Martes"]))
r = [mk() for _ in range(4)]
check("contadores j1", r[0][1]["justAnt"] == 0 and r[0][1]["justRest"] == 2)
check("contadores j3", r[2][1]["justAnt"] == 2 and r[2][1]["justRest"] == 0)
check("límite de 3", r[3][0] == 409)
check("sin días", call(d, "POST", "/api/justificantes", dict(noControl=nc, idEmpleado=tid, cuatrimestre="Mayo-Agosto", motivo="Salud", diaJustificados=[]))[0] == 400)
check("no borra alumno con justificantes", call(d, "DELETE", f"/api/alumnos/{nc}")[0] == 409)
j1, j2 = r[0][1]["idJustificante"], r[1][1]["idJustificante"]

s = client(); call(s, "POST", "/api/login", {"usuario": "secretaria", "contrasena": "secretaria123"})
check("secretaria no crea", call(s, "POST", "/api/justificantes", {})[0] == 403)
check("secretaria no ve empleados", call(s, "GET", "/api/empleados")[0] == 403)
check("error exige observación", call(s, "PUT", f"/api/justificantes/{j1}/estatus", {"estatusJustificante": "Error"})[0] == 400)
st, e1 = call(s, "PUT", f"/api/justificantes/{j1}/estatus", {"estatusJustificante": "Error", "observaciones": "Falta firma"})
check("marcar error", st == 200 and e1["estatusJustificante"] == "Error")
call(s, "PUT", f"/api/justificantes/{j2}/estatus", {"estatusJustificante": "Validado"})

t = client(); call(t, "POST", "/api/login", {"usuario": "tutor", "contrasena": "tutor123"})
body = dict(noControl=nc, cuatrimestre="Enero-Abril", motivo="Salud", diaJustificados=["Lunes"], observaciones="Corregido")
st, ed = call(t, "PUT", f"/api/justificantes/{j1}", body)
check("tutor corrige y reenvía", st == 200 and ed["estatusJustificante"] == "Revisando")
check("tutor no edita validado", call(t, "PUT", f"/api/justificantes/{j2}", body)[0] == 403)
check("tutor no valida", call(t, "PUT", f"/api/justificantes/{j1}/estatus", {"estatusJustificante": "Validado"})[0] == 403)

a = client()
check("alumno inexistente", call(a, "POST", "/api/login-alumno", {"noControl": "nope"})[0] == 401)
check("login alumno", call(a, "POST", "/api/login-alumno", {"noControl": nc})[0] == 200)
check("alumno solo lo suyo", all(x["noControl"] == nc for x in call(a, "GET", "/api/justificantes")[1]))
check("alumno no ve alumnos", call(a, "GET", "/api/alumnos")[0] == 403)
st, o = call(a, "POST", "/api/justificantes", dict(noControl="1224100829", idEmpleado=tid, cuatrimestre="Septiembre-Diciembre", motivo="Salud", diaJustificados=["Lunes"], estatusJustificante="Validado"))
check("alumno: control y estatus forzados", st == 200 and o["noControl"] == nc and o["estatusJustificante"] == "Revisando")

call(d, "DELETE", f"/api/justificantes/{j1}")
lst = sorted([x for x in call(d, "GET", f"/api/justificantes?noControl={nc}")[1] if x["cuatrimestre"] == "Enero-Abril"], key=lambda x: x["idJustificante"])
check("recalcula al borrar", len(lst) == 2 and lst[1]["justAnt"] == 1 and lst[1]["justRest"] == 1)

st, ne = call(d, "POST", "/api/empleados", dict(nombre="N", apellidoPat="A", apellidoMat="B", extensionTel=5, nombreUsuario="nuevo", contrasena="secreto1", idTipoEmpleado=12))
check("crear empleado", st == 200)
check("usuario duplicado", call(d, "POST", "/api/empleados", dict(nombre="N", apellidoPat="A", apellidoMat="B", extensionTel=5, nombreUsuario="nuevo", contrasena="secreto1", idTipoEmpleado=12))[0] == 409)
check("login nuevo", call(client(), "POST", "/api/login", {"usuario": "nuevo", "contrasena": "secreto1"})[0] == 200)
check("tutorado", call(d, "POST", "/api/tutorados", dict(idEmpleado=ne["idEmpleado"], grupo="b", cuatrimestre="En - Abr"))[0] == 200)
check("tipo en uso", call(d, "DELETE", "/api/tipos/12")[0] == 409)
check("no se autoelimina", call(d, "DELETE", f"/api/empleados/{next(e['idEmpleado'] for e in emps if e['nombreUsuario']=='director')}")[0] == 400)
check("sin JSON → 415", d.post("/api/alumnos", data="x").status_code == 415)
print("OK" if not fails else f"{fails} fallas"); sys.exit(1 if fails else 0)
