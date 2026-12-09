"""Helpers evaluated in the selected script configuration's parameter context."""

from contextvars import ContextVar
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys
from threading import RLock
from uuid import uuid4


# The loader receives this dictionary as an argument. Imported helpers read it
# while parameters.py executes, without needing it passed into every helper.
# ContextVar isolates nested loads; the loader restores the previous context.
_parameter_context = ContextVar("rpp_parameter_context", default=None)
_parameter_load_lock = RLock()


def get_namespace() -> str:
    return (_parameter_context.get() or {}).get("namespace", "").strip("/")


def get_parameter_context() -> dict:
    """Read a copy of the context supplied to the current parameter load."""
    return deepcopy(_parameter_context.get() or {})


def append_namespace(name: str) -> str:
    """Prefix a name with the current script namespace, without a leading slash."""
    return "/".join(part for part in (get_namespace(), name.strip("/")) if part)


def load_component_parameters(component_path: str | Path, parameter_context: dict | None = None):
    """Evaluate a fresh parameters module with this load's configuration context."""
    if parameter_context is not None and not isinstance(parameter_context, dict):
        raise TypeError("Script parameters must be a dictionary")
    context = deepcopy(parameter_context or {})
    namespace = context.get("namespace", "")
    if not isinstance(namespace, str):
        raise TypeError("Script namespace must be a string")
    path = Path(component_path) / "params" / "parameters.py"
    if not path.is_file():
        raise RuntimeError(f"Parameters module not found at path: {path}")
    module_name = f"_rpp_parameters_{uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    # Local imports and sys.modules are shared by the interpreter. Serialize
    # evaluation and restore both even if a parameter module raises.
    with _parameter_load_lock:
        token = _parameter_context.set(context)
        directory = str(path.parent.resolve())
        added_path = directory not in sys.path
        if added_path:
            sys.path.insert(0, directory)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
            if not hasattr(module, "ComponentParameters"):
                raise RuntimeError("The parameters.py module does not contain a 'ComponentParameters' class.")
            return module.ComponentParameters
        finally:
            sys.modules.pop(module_name, None)
            if added_path and directory in sys.path:
                sys.path.remove(directory)
            _parameter_context.reset(token)
