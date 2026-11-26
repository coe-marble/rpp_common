"""Backend selection without ROS or any application runtime."""

import builtins
import io
import logging
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest

from rpp_common.logger import LogLevel, LoggerOptions, RppLogger


def test_native_default_never_imports_ros(monkeypatch, caplog):
    import_module = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "rclpy" or name.startswith("rclpy."):
            raise AssertionError("Native logging must not import ROS")
        return import_module(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    logger = RppLogger("test.rpp.native")
    with caplog.at_level(logging.INFO, logger="test.rpp.native"):
        logger.info("Registered %s (%d plugins)", "examples", 3)
    assert not logger.use_ros_logging
    record = caplog.records[-1]
    assert record.message == "Registered examples (3 plugins)"
    assert record.pathname == __file__


@pytest.mark.parametrize("use_native", [True, False])
def test_cli_mode_owns_console_formatting_and_never_imports_ros(monkeypatch, capsys, use_native):
    import_module = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "rclpy" or name.startswith("rclpy."):
            raise AssertionError("CLI mode must not import ROS")
        return import_module(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    monkeypatch.setenv("NO_COLOR", "1")
    logger = RppLogger("test.rpp.cli", is_cli=True, use_native=use_native)
    logger.info("Type registration order:\n  plugin_types/localization.capnp")
    # Other instances of the same named logger also inherit the CLI output.
    RppLogger("test.rpp.cli", use_native=True).info("Registered %s", "Example")
    logger.warning("Warning %s", "example")
    logger.error("Failed %s", "Other")
    assert not logger.use_ros_logging
    output = capsys.readouterr()
    assert not output.out
    assert output.err == ("Type registration order:\n  plugin_types/localization.capnp\n"
                          "Registered Example\nWARNING: Warning example\nERROR: Failed Other\n")


@pytest.mark.parametrize("method,severity", [
    ("debug", logging.DEBUG), ("info", logging.INFO),
    ("warn", logging.WARNING), ("warning", logging.WARNING), ("error", logging.ERROR),
])
def test_native_levels_and_arguments(caplog, method, severity):
    logger = RppLogger("test.rpp.levels", use_native=True)
    with caplog.at_level(logging.DEBUG, logger="test.rpp.levels"):
        getattr(logger, method)("Plugin %s", "Example")
    assert caplog.records[-1].levelno == severity
    assert caplog.records[-1].message == "Plugin Example"


def test_options_level_and_exception_traceback(caplog):
    logger = RppLogger(LoggerOptions(level=LogLevel.WARN, name="test.rpp.errors"))
    with caplog.at_level(logging.DEBUG, logger="test.rpp.errors"):
        logger.info("hidden")
        try:
            raise ValueError("compiler failed")
        except ValueError:
            logger.exception("Cannot register %s", "Example")
    assert len(caplog.records) == 1
    assert caplog.records[0].exc_info[0] is ValueError
    assert "Cannot register Example" in caplog.text
    assert "compiler failed" in caplog.text


@pytest.mark.parametrize("initialized", [True, False])
def test_ros_is_explicit_and_falls_back_to_native(monkeypatch, initialized, caplog):
    ros = ModuleType("rclpy")
    ros.ok = Mock(return_value=initialized)
    ros_logging = ModuleType("rclpy.logging")
    backend = Mock()
    ros_logging.get_logger = Mock(return_value=backend)
    monkeypatch.setitem(sys.modules, "rclpy", ros)
    monkeypatch.setitem(sys.modules, "rclpy.logging", ros_logging)
    logger = RppLogger("test.rpp.ros", use_native=False)
    with caplog.at_level(logging.INFO, logger="test.rpp.ros"):
        logger.info("Plugin %s", "Example")
    assert logger.use_ros_logging is initialized
    if initialized:
        backend.info.assert_called_once_with("Plugin Example")
        ros_logging.get_logger.assert_called_once_with("test.rpp.ros")
        assert not caplog.records
    else:
        ros_logging.get_logger.assert_not_called()
        assert caplog.records[-1].message == "Plugin Example"


@pytest.mark.parametrize("terminal,no_color,term,colored", [
    (True, False, "xterm-256color", True), (False, False, "xterm", False),
    (True, True, "xterm", False), (True, False, "dumb", False),
])
def test_console_owns_formatting_colors_and_handler_replacement(
        monkeypatch, terminal, no_color, term, colored):
    class Console(io.StringIO):
        def isatty(self):
            return terminal

    monkeypatch.setenv("TERM", term)
    monkeypatch.delenv("NO_COLOR", raising=False)
    if no_color:
        monkeypatch.setenv("NO_COLOR", "1")
    first, second = Console(), Console()
    logger = RppLogger("test.rpp.console", use_native=True)
    logger.configure_console(stream=first)
    logger.configure_console(stream=second)
    logger.info("Registered %s", "Example")
    logger.error("Failed %s", "Other")
    assert first.getvalue() == ""
    error = "ERROR: Failed Other"
    if colored:
        error = f"\033[31m{error}\033[0m"
    assert second.getvalue() == f"INFO: Registered Example\n{error}\n"


def test_sink_receives_formatted_logs_then_detaches():
    messages = []
    logger = RppLogger("test.rpp.sink", use_native=True)
    subscription = logger.add_sink(messages.append)
    logger.debug("below sink level")
    logger.info("Found %d plugins", 3)
    subscription.close()
    subscription.close()
    logger.info("detached")
    assert messages == ["Found 3 plugins"]
