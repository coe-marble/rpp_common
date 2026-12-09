# rpp_common

Shared Cap'n Proto contracts, data definitions, and parameter declarations for RPP.

The bundled `rpp_common` schemas contain plugin annotations (`anot.capnp`) and
shared message types (`msgs.capnp`). Control, estimation, and model plugin
contracts live in `rpp_interfaces`.

Generated owning C++ wrappers use `hintSize` to reserve space for variable-size
fields when their expected sizes are known:

```capnp
using Rpp = import "rpp_common/anot.capnp";

struct Sample {
  values @0 :List(Float64) $Rpp.hintSize(6);
  label @1 :Text $Rpp.hintSize(32);
  payload @2 :Data $Rpp.hintSize(128);
}
```

List hints count elements. Text hints count UTF-8 bytes, excluding the terminating
NUL; Data hints count bytes. They reserve initial message capacity without
setting field values, changing list lengths, or limiting later growth. A struct
list reserves its elements' fixed storage; variable data inside those elements
can require further capacity. The annotation ID is `0xabcdef0000000000`.

A script configuration can provide shared script parameters.

```json
"simulation": {
  "ScriptParameters": {"namespace": "jetski"},
  "Components": {}
}
```

Both runtimes supply this dictionary while evaluating each component's
`parameters.py`, including nested components and later loads:

```python
from rpp_common.parameter_helpers import append_namespace

class ComponentParameters:
    world_frame = append_namespace("map")
    body_frame = append_namespace("base_link")
```

These become `jetski/map` and `jetski/base_link`. An absent or empty namespace
leaves the names unqualified. The loader restores the previous context after
each evaluation. Namespace is currently the only name-resolution input.
Use **Configure Script** to set the namespace or add custom fields to the
selected configuration. The runtime name in the same dialog applies to the
whole script. Plugins read the supplied map through
`context.get_parameter_context()`; it remains available after parameter loading.
The runtime stores it as the existing `Parameters` dictionary. C++ plugins use
`context.get_parameter_context().get<std::string>("namespace")`; Python plugins
use `.get("namespace")` or `.get_as()` for structured values. JSON is decoded
when reading configuration files and encoded only for process transport.

`rpp_common.logger.RppLogger` provides logging for RPP tooling and runtimes.
`from rpp_py.logger import RppLogger` remains supported.

```python
from rpp_common.logger import RppLogger

logger = RppLogger("my_tool", is_cli=True)
logger.info("Registered %s", "Example")
```

Native Python logging is the default and never imports ROS. Use
`use_native=False` to select ROS logging when `rclpy` is initialized; otherwise
the logger falls back to Python logging. `LoggerOptions.level` still filters
messages, and native logging also honors its configured handlers and levels.

`is_cli=True` selects native logging and configures console output automatically.
Informational messages have no `INFO:` prefix; warnings and errors retain their
severity labels and terminal colors. Native logging without CLI mode remains
available through `use_native=True` and `configure_console()`.

Use `logger.info(message, extra={"rpp_color": "yellow"})` to highlight an
informational message in the console while keeping its severity unchanged.
Colors are disabled for redirected output, `TERM=dumb`, or `NO_COLOR`.

Console formatting, colors and handler replacement belong to the logger.
`logger.add_sink(callback)` returns a subscription with `close()` for GUI log
views; callbacks receive formatted messages on the logging thread, so GUI callers
should pass a queued signal emitter. Exception traces and printf-style arguments
are supported. CI runs the logger tests without ROS dependencies.

Documentation is maintained in `rpp_docs`:

- [Plugin types and interfaces](../../rpp_docs/docs/plugins-and-plugin-types.md).
- [System architecture](../../rpp_docs/docs/architecture.md).

[Read the guide on GitHub](https://github.com/coe-marble/rpp_docs/blob/develop/docs/plugins-and-plugin-types.md).
