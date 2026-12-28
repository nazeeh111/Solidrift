"""Cache immutable geometry snapshots, never native solver results."""
from copy import deepcopy
from functools import lru_cache

from .guard import _contact, admission_error, check_exact as raw_check


@lru_cache(maxsize=256)
def _cached(vertices, faces):
    return raw_check(vertices, faces)


def clear_cache():
    """Reset both exact-geometry caches between isolated measurements."""
    _cached.cache_clear()
    _contact.cache_clear()


def check_exact(vertices, faces):
    error = admission_error(vertices, faces)
    if error:
        return {'valid': False, 'reasons': [error]}
    result = _cached(tuple(map(tuple, vertices)), tuple(map(tuple, faces)))
    return deepcopy(result)
