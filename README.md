# rpp_common

Shared Cap'n Proto contracts, data definitions, and parameter declarations for RPP.

The bundled `rpp_common` schemas contain plugin annotations (`anot.capnp`) and
shared message types (`msgs.capnp`). Control, estimation, and model plugin
contracts live in `rpp_interfaces`.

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
