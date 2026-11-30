from concurrent.futures import ThreadPoolExecutor
import sys

import pytest

from rpp_common.parameter_helpers import append_namespace, get_namespace, get_parameter_context, load_component_parameters


def write_parameters(folder, source):
    path = folder / "params/parameters.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return folder


@pytest.fixture
def component(tmp_path):
    return write_parameters(tmp_path, '''
from rpp_common.parameter_helpers import append_namespace, get_namespace
class ComponentParameters:
    namespace = get_namespace()
    world = append_namespace("map")
    body = append_namespace("/base_link/")
''')


def test_reloading_one_component_resolves_each_namespace_without_leaking(component):
    first = load_component_parameters(component, {"namespace": "/boat_a/"})
    second = load_component_parameters(component, {"namespace": "fleet/boat_b"})
    root = load_component_parameters(component)
    assert (first.namespace, first.world, first.body) == ("boat_a", "boat_a/map", "boat_a/base_link")
    assert (second.world, second.body) == ("fleet/boat_b/map", "fleet/boat_b/base_link")
    assert (root.world, root.body) == ("map", "base_link")
    assert get_namespace() == ""
    assert append_namespace("map") == "map"


def test_failed_parameter_load_restores_namespace_modules_and_search_path(tmp_path):
    component = write_parameters(tmp_path, 'raise RuntimeError("broken parameters")\n')
    previous_modules = set(sys.modules)
    previous_path = list(sys.path)
    with pytest.raises(RuntimeError, match="broken parameters"):
        load_component_parameters(component, {"namespace": "failed"})
    assert get_namespace() == ""
    assert sys.path == previous_path
    assert not any(name.startswith("_rpp_parameters_") for name in set(sys.modules) - previous_modules)


def test_parallel_loads_keep_their_own_namespace(component):
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda name: load_component_parameters(component, {"namespace": name}).world,
                                    ("boat_a", "boat_b")))
    assert results == ["boat_a/map", "boat_b/map"]
    assert get_namespace() == ""


def test_nested_parameter_load_restores_the_outer_namespace(tmp_path):
    inner = write_parameters(tmp_path / "inner", '''
from rpp_common.parameter_helpers import append_namespace
class ComponentParameters:
    world = append_namespace("map")
''')
    outer = write_parameters(tmp_path / "outer", f'''
from rpp_common.parameter_helpers import append_namespace, load_component_parameters
class ComponentParameters:
    before = append_namespace("map")
    inner = load_component_parameters({str(inner)!r}, {{"namespace": "inner"}}).world
    after = append_namespace("map")
''')
    parameters = load_component_parameters(outer, {"namespace": "outer"})
    assert (parameters.before, parameters.inner, parameters.after) == ("outer/map", "inner/map", "outer/map")


def test_parameter_context_keeps_additional_entries_and_owns_its_values(tmp_path):
    component = write_parameters(tmp_path, '''
from rpp_common.parameter_helpers import get_parameter_context
class ComponentParameters:
    context = get_parameter_context()
''')
    supplied = {"namespace": "boat", "options": {"enabled": True}, "ids": [1, 2]}
    parameters = load_component_parameters(component, supplied)
    assert parameters.context == supplied
    parameters.context["ids"].append(3)
    assert supplied["ids"] == [1, 2]
    assert get_parameter_context() == {}
