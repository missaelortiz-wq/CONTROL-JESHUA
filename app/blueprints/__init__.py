from functools import wraps
from flask import abort, g, redirect, url_for


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.usuario is None:
                return redirect(url_for("auth.login"))
            if g.usuario["rol"] not in roles:
                abort(403, description="No tienes permisos para acceder a esta sección.")
            return view(*args, **kwargs)
        return wrapped
    return decorator
