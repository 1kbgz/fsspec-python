"""Options for the chained filesystem."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, dataclass_transform

try:
    import pydantic
except ModuleNotFoundError as exc:
    if exc.name != "pydantic":
        raise
    pydantic = None

_PYDANTIC_V2 = pydantic is not None and pydantic.VERSION.startswith("2.")


@dataclass_transform(frozen_default=True, kw_only_default=True, field_specifiers=(field,))
def _options(cls):
    if _PYDANTIC_V2:
        from pydantic import ConfigDict, ValidationError, model_validator
        from pydantic.dataclasses import dataclass as validated
        from pydantic_core import InitErrorDetails

        @model_validator(mode="wrap")
        @classmethod
        def redact_errors(cls, data, handler):
            try:
                return handler(data)
            except ValidationError as exc:
                # Pydantic's hide_input_in_errors only applies to str(exc).
                errors = [
                    InitErrorDetails(
                        type=error["type"],
                        loc=error["loc"][:1] + ("[key]",) if error["loc"][-1:] == ("[key]",) else error["loc"],
                        ctx=error.get("ctx", {}),
                        input="<redacted>",
                    )
                    for error in exc.errors(include_input=False)
                ]
                raise ValidationError.from_exception_data(exc.title, errors, hide_input=True) from None

        cls._redact_errors = redact_errors
        config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)
        return validated(cls, config=config, frozen=True, kw_only=True)
    return dataclass(cls, frozen=True, kw_only=True)


@_options
class PythonFileSystemOptions:
    """Options for selecting and configuring a target filesystem."""

    target_protocol: str | None = None
    target_options: Mapping[str, Any] | None = field(default=None, repr=False)
    fs: Any = field(default=None, repr=False)
    install: bool = True

    def __post_init__(self):
        if self.target_protocol is not None and not isinstance(self.target_protocol, str):
            raise TypeError("target_protocol must be a string")
        if self.target_options is not None and (
            not isinstance(self.target_options, Mapping) or not all(isinstance(name, str) for name in self.target_options)
        ):
            raise TypeError("target_options must be a mapping with string keys")
        if not isinstance(self.install, bool):
            raise TypeError("install must be a bool")
