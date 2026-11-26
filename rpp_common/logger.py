"""RPP logging with a native Python backend or optional ROS logging."""

import logging
import os
import sys


class LogLevel:
    DEBUG = 0
    INFO = 1
    WARN = 2
    ERROR = 3


class LoggerOptions:
    def __init__(self, level=LogLevel.DEBUG, name="rpp_logger"):
        self.level = level
        self.name = name


_NATIVE_LEVELS = {
    LogLevel.DEBUG: logging.DEBUG,
    LogLevel.INFO: logging.INFO,
    LogLevel.WARN: logging.WARNING,
    LogLevel.ERROR: logging.ERROR,
}


class _ConsoleFormatter(logging.Formatter):
    def __init__(self, use_color, is_cli=False):
        super().__init__("%(levelname)s: %(message)s")
        self.use_color = use_color
        self.is_cli = is_cli

    def formatMessage(self, record):
        if self.is_cli and record.levelno == logging.INFO:
            return record.message
        return super().formatMessage(record)

    def format(self, record):
        message = super().format(record)
        if self.use_color:
            if record.levelno >= logging.ERROR:
                return f"\033[31m{message}\033[0m"
            if record.levelno >= logging.WARNING or getattr(record, "rpp_color", None) == "yellow":
                return f"\033[33m{message}\033[0m"
        return message


class _CallbackHandler(logging.Handler):
    def __init__(self, callback, level):
        super().__init__(level)
        self.callback = callback

    def emit(self, record):
        self.callback(self.format(record))


class _LogSubscription:
    def __init__(self, logger, handler, previous_level):
        self.logger = logger
        self.handler = handler
        self.previous_level = previous_level

    def close(self):
        if self.handler is not None:
            self.logger.removeHandler(self.handler)
            self.handler.close()
            self.logger.setLevel(self.previous_level)
            self.handler = None


class RppLogger:
    def __init__(self, options: LoggerOptions | str | None = None, *,
                 use_native: bool = True, is_cli: bool = False):
        if options is None:
            options = LoggerOptions()
        elif isinstance(options, str):
            options = LoggerOptions(name=options)
        self.options = options
        self.is_cli = is_cli
        self._native_logger = logging.getLogger(options.name)
        self.use_ros_logging = False
        if is_cli:
            self.configure_console()
        elif not use_native:
            try:
                import rclpy
                if rclpy.ok():
                    from rclpy.logging import get_logger
                    self._ros_logger = get_logger(options.name)
                    self.use_ros_logging = True
            except ImportError:
                pass

    def configure_console(self, *, stream=None, level=LogLevel.INFO):
        """Configure this named logger's console output; safe to call again."""
        target = self._native_logger
        for handler in list(target.handlers):
            if handler.get_name() == "rpp_console":
                target.removeHandler(handler)
                handler.close()
        stream = sys.stderr if stream is None else stream
        handler = logging.StreamHandler(stream)
        handler.set_name("rpp_console")
        handler.setFormatter(_ConsoleFormatter(
            use_color=stream.isatty() and os.environ.get("TERM") != "dumb"
            and "NO_COLOR" not in os.environ, is_cli=self.is_cli))
        target.addHandler(handler)
        target.setLevel(_NATIVE_LEVELS[level])
        target.propagate = False

    def add_sink(self, callback, *, level=LogLevel.INFO):
        """Subscribe to formatted native messages; close the returned subscription to detach.

        The callback runs on the logging thread. GUIs should supply a queued
        signal emitter, so worker threads never access widgets directly.
        """
        target = self._native_logger
        previous_level = target.level
        handler = _CallbackHandler(callback, _NATIVE_LEVELS[level])
        target.addHandler(handler)
        if target.getEffectiveLevel() > handler.level:
            target.setLevel(handler.level)
        return _LogSubscription(target, handler, previous_level)

    def _log(self, level, native_level, method, message, args, kwargs):
        if self.options.level > level:
            return
        if self.use_ros_logging:
            if args:
                message = message % args
            if kwargs.pop("exc_info", False):
                import traceback
                message = f"{message}\n{traceback.format_exc().rstrip()}"
            getattr(self._ros_logger, method)(message, **kwargs)
        else:
            kwargs.setdefault("stacklevel", 3)
            self._native_logger.log(native_level, message, *args, **kwargs)

    def debug(self, message, *args, **kwargs):
        self._log(LogLevel.DEBUG, logging.DEBUG, "debug", message, args, kwargs)

    def info(self, message, *args, **kwargs):
        self._log(LogLevel.INFO, logging.INFO, "info", message, args, kwargs)

    def warn(self, message, *args, **kwargs):
        self._log(LogLevel.WARN, logging.WARNING, "warning", message, args, kwargs)

    def warning(self, message, *args, **kwargs):
        self._log(LogLevel.WARN, logging.WARNING, "warning", message, args, kwargs)

    def error(self, message, *args, **kwargs):
        self._log(LogLevel.ERROR, logging.ERROR, "error", message, args, kwargs)

    def exception(self, message, *args, **kwargs):
        kwargs.setdefault("exc_info", True)
        self._log(LogLevel.ERROR, logging.ERROR, "error", message, args, kwargs)
