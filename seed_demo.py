"""Datos de ejemplo opcionales:  python seed_demo.py"""
import app  # crea la BD y los usuarios iniciales si no existen

con = app.connect()
for alumno in [
    ("1224100829", "Matías", "Solís", "Torres", "4671274902"),
    ("1224100825", "Ana", "Ramírez", "López", "4621234567"),
    ("1224100824", "Luis", "Hernández", "Gómez", "4629876543"),
]:
    con.execute("""IF NOT EXISTS (SELECT 1 FROM alumno WHERE noControl = ?)
                   INSERT INTO alumno (noControl,nombre,apellidoPat,apellidoMat,telefono) VALUES (?,?,?,?,?)""",
                (alumno[0], *alumno))

t = con.execute("SELECT idEmpleado FROM empleado WHERE nombreUsuario='tutor'").fetchone()
if t:
    con.execute("""IF NOT EXISTS (SELECT 1 FROM tutorado WHERE idEmpleado = ? AND grupo = ?)
                   INSERT INTO tutorado (idEmpleado,grupo,cuatrimestre) VALUES (?,?,?)""",
                (t[0], "A", t[0], "A", "En - Abr"))
con.close()
print("Datos de ejemplo cargados.")
