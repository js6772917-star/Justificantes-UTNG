"""Errores y validaciones que comparten los modelos y los controladores."""


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def bad(m): return HttpError(400, m)
def forbidden(): return HttpError(403, "No tienes permiso para esta acción.")
def not_found(m="No encontrado."): return HttpError(404, m)


def s_(v): return "" if v is None else str(v).strip()


def required(obj, fields):
    for k, label in fields.items():
        if not s_(obj.get(k)):
            raise bad(f"Ingresar {label}.")


def to_int(v, label):
    try:
        if isinstance(v, bool) or (isinstance(v, float) and not v.is_integer()):
            raise ValueError
        return int(str(v).strip())
    except ValueError:
        raise bad(f"{label} debe ser un número entero.")
