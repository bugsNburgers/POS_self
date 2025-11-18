from __future__ import annotations
from collections import deque
from types import SimpleNamespace
from typing import Any, Deque, Dict, List, Sequence


class StreamlitStop(RuntimeError):
    """Raised when a fake st.stop() is invoked."""


class _SessionState(dict):
    """Dict-like object that also supports attribute access."""

    def __getattr__(self, item: str):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key: str, value: Any) -> None:
        self[key] = value

    def __delattr__(self, item: str) -> None:
        del self[item]


class _ContextBlock:
    def __init__(self, owner: "FakeStreamlit") -> None:
        self._owner = owner

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def __getattr__(self, item: str):
        return getattr(self._owner, item)


class _Spinner(_ContextBlock):
    def __init__(self, label: str):
        self.label = label


class _Form(_ContextBlock):
    def __init__(self, name: str):
        self.name = name


class _Expander(_ContextBlock):
    def __init__(self, label: str, expanded: bool):
        self.label = label
        self.expanded = expanded


class FakeStreamlit:
    """Lightweight test double for the streamlit module."""

    def __init__(self, sequences: Dict[str, Sequence[Any]] | None = None):
        self.session_state: _SessionState = _SessionState()
        self._queues: Dict[str, Deque[Any]] = {
            name: deque(values) for name, values in (sequences or {}).items()
        }
        self.calls: List[tuple[str, tuple[Any, ...], Dict[str, Any]]] = []
        self.reruns = 0
        self.column_config = SimpleNamespace(
            TextColumn=lambda *args, **kwargs: ("text", args, kwargs),
            DatetimeColumn=lambda *args, **kwargs: ("datetime", args, kwargs),
            NumberColumn=lambda *args, **kwargs: ("number", args, kwargs),
        )

    # Utility -----------------------------------------------------------------
    def _record(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.calls.append((name, args, kwargs))

    def _pop_value(self, name: str, default: Any = None) -> Any:
        queue = self._queues.get(name)
        if queue and len(queue) > 0:
            value = queue.popleft()
            return value() if callable(value) else value
        return default() if callable(default) else default

    def _ctx_tuple(self, count: int) -> tuple[_ContextBlock, ...]:
        return tuple(_ContextBlock(self) for _ in range(count))

    # Basic display -----------------------------------------------------------
    def set_page_config(self, *args: Any, **kwargs: Any) -> None:
        self._record("set_page_config", *args, **kwargs)

    def header(self, *args: Any, **kwargs: Any) -> None:
        self._record("header", *args, **kwargs)

    def subheader(self, *args: Any, **kwargs: Any) -> None:
        self._record("subheader", *args, **kwargs)

    def title(self, *args: Any, **kwargs: Any) -> None:
        self._record("title", *args, **kwargs)

    def write(self, *args: Any, **kwargs: Any) -> None:
        self._record("write", *args, **kwargs)

    def markdown(self, *args: Any, **kwargs: Any) -> None:
        self._record("markdown", *args, **kwargs)

    def caption(self, *args: Any, **kwargs: Any) -> None:
        self._record("caption", *args, **kwargs)

    def divider(self, *args: Any, **kwargs: Any) -> None:
        self._record("divider", *args, **kwargs)

    def info(self, *args: Any, **kwargs: Any) -> None:
        self._record("info", *args, **kwargs)

    def warning(self, *args: Any, **kwargs: Any) -> None:
        self._record("warning", *args, **kwargs)

    def success(self, *args: Any, **kwargs: Any) -> None:
        self._record("success", *args, **kwargs)

    def error(self, *args: Any, **kwargs: Any) -> None:
        self._record("error", *args, **kwargs)

    def balloons(self) -> None:
        self._record("balloons")

    def json(self, *args: Any, **kwargs: Any) -> None:
        self._record("json", *args, **kwargs)

    def code(self, *args: Any, **kwargs: Any) -> None:
        self._record("code", *args, **kwargs)

    def table(self, *args: Any, **kwargs: Any) -> None:
        self._record("table", *args, **kwargs)

    def dataframe(self, *args: Any, **kwargs: Any) -> None:
        self._record("dataframe", *args, **kwargs)

    def bar_chart(self, *args: Any, **kwargs: Any) -> None:
        self._record("bar_chart", *args, **kwargs)

    def line_chart(self, *args: Any, **kwargs: Any) -> None:
        self._record("line_chart", *args, **kwargs)

    def progress(self, *args: Any, **kwargs: Any) -> None:
        self._record("progress", *args, **kwargs)

    # Layout helpers ---------------------------------------------------------
    def columns(self, spec) -> tuple[_ContextBlock, ...]:
        count = spec if isinstance(spec, int) else len(spec)
        cols = self._ctx_tuple(count)
        self._record("columns", spec)
        return cols

    def tabs(self, labels: Sequence[str]) -> tuple[_ContextBlock, ...]:
        tabs = self._ctx_tuple(len(labels))
        self._record("tabs", labels)
        return tabs

    def expander(self, label: str, expanded: bool = False) -> _Expander:
        self._record("expander", label, expanded)
        return _Expander(label, expanded)

    def spinner(self, label: str) -> _Spinner:
        self._record("spinner", label)
        return _Spinner(label)

    def form(self, name: str) -> _Form:
        self._record("form", name)
        return _Form(name)

    # Inputs -----------------------------------------------------------------
    def text_input(self, *args: Any, **kwargs: Any) -> str:
        default = kwargs.get("value", "")
        value = self._pop_value("text_input", default)
        self._record("text_input", *args, **kwargs)
        return value

    def text_area(self, *args: Any, **kwargs: Any) -> str:
        default = kwargs.get("value", "")
        value = self._pop_value("text_area", default)
        self._record("text_area", *args, **kwargs)
        return value

    def selectbox(self, *args: Any, **kwargs: Any) -> Any:
        options: Sequence[Any] = kwargs.get("options") or args[1]
        index = kwargs.get("index", 0)
        default = options[index]
        value = self._pop_value("selectbox", default)
        self._record("selectbox", *args, **kwargs)
        return value

    def multiselect(self, *args: Any, **kwargs: Any) -> List[Any]:
        default = kwargs.get("default", [])
        value = self._pop_value("multiselect", default)
        self._record("multiselect", *args, **kwargs)
        return value

    def slider(self, *args: Any, **kwargs: Any) -> Any:
        default = kwargs.get("value")
        if default is None:
            min_val = kwargs.get("min_value", 0)
            max_val = kwargs.get("max_value", 0)
            default = (min_val + max_val) / 2 if isinstance(min_val, (int, float)) else min_val
        value = self._pop_value("slider", default)
        self._record("slider", *args, **kwargs)
        return value

    def number_input(self, *args: Any, **kwargs: Any) -> Any:
        default = kwargs.get("value", kwargs.get("min_value", 0))
        value = self._pop_value("number_input", default)
        self._record("number_input", *args, **kwargs)
        return value

    def date_input(self, *args: Any, **kwargs: Any) -> Any:
        default = kwargs.get("value")
        value = self._pop_value("date_input", default)
        self._record("date_input", *args, **kwargs)
        return value

    def checkbox(self, *args: Any, **kwargs: Any) -> bool:
        default = kwargs.get("value", False)
        value = self._pop_value("checkbox", default)
        self._record("checkbox", *args, **kwargs)
        return value

    def radio(self, *args: Any, **kwargs: Any) -> Any:
        options: Sequence[Any] = kwargs.get("options") or args[1]
        index = kwargs.get("index", 0)
        default = options[index]
        value = self._pop_value("radio", default)
        self._record("radio", *args, **kwargs)
        return value

    def button(self, *args: Any, **kwargs: Any) -> bool:
        value = bool(self._pop_value("button", False))
        if kwargs.get("disabled"):
            value = False
        self._record("button", *args, **kwargs)
        return value

    def form_submit_button(self, *args: Any, **kwargs: Any) -> bool:
        value = bool(self._pop_value("form_submit_button", False))
        if kwargs.get("disabled"):
            value = False
        self._record("form_submit_button", *args, **kwargs)
        return value

    def file_uploader(self, *args: Any, **kwargs: Any) -> Any:
        value = self._pop_value("file_uploader")
        self._record("file_uploader", *args, **kwargs)
        return value

    def download_button(self, *args: Any, **kwargs: Any) -> None:
        self._record("download_button", *args, **kwargs)

    # Misc -------------------------------------------------------------------
    def metric(self, *args: Any, **kwargs: Any) -> None:
        self._record("metric", *args, **kwargs)

    def stop(self) -> None:
        raise StreamlitStop()

    def rerun(self) -> None:
        self.reruns += 1
        self._record("rerun")


def load_page(run_path: str, st_double: FakeStreamlit, monkeypatch, patches: Dict[str, Any] | None = None) -> None:
    """Execute a Streamlit page with the provided fake st module and patches."""
    import runpy
    import sys

    monkeypatch.setitem(sys.modules, "streamlit", st_double)

    if patches:
        for target, replacement in patches.items():
            monkeypatch.setattr(target, replacement, raising=False)

    runpy.run_path(run_path, run_name="__main__")
