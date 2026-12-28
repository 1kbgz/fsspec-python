from __future__ import annotations

import inspect
from typing import ClassVar

from fsspec import filesystem, register_implementation
from fsspec.implementations.chained import ChainedFileSystem

from ._storage_options import PythonFileSystemOptions

__all__ = ("PythonFileSystem",)


class PythonFileSystem(ChainedFileSystem):
    """Python import filesystem"""

    protocol: ClassVar[str] = "python"
    storage_options_type = PythonFileSystemOptions
    root: str = "/"

    def __init__(self, target_protocol=None, target_options=None, fs=None, install: bool = True, **kwargs):
        """
        Args:
            target_protocol: str (optional) Target filesystem protocol. Provide either this or ``fs``.
            target_options: dict or None Passed to the instantiation of the FS, if fs is None.
            fs: filesystem instance The target filesystem to run against. Provide this or ``protocol``.
        """
        super().__init__(**kwargs)

        if fs is None and target_protocol is None:
            raise ValueError("Please provide filesystem instance(fs) or target_protocol")
        if not (fs is None) ^ (target_protocol is None):
            raise ValueError("Both filesystems (fs) and target_protocol may not be both given.")

        self.storage_options_type(target_protocol=target_protocol, target_options=target_options, fs=fs, install=install)
        target_options = target_options or {}
        self.fs = fs if fs is not None else filesystem(target_protocol, **target_options)
        self.target_protocol = (
            target_protocol if isinstance(target_protocol, str) else (self.fs.protocol if isinstance(self.fs.protocol, str) else self.fs.protocol[0])
        )

        if isinstance(self.fs, ChainedFileSystem):
            self.root = "/"
            kwargs.pop("fo", None)
        else:
            self.root = kwargs.get("fo", "") or "/"

        if install:
            from .importer import install_importer

            install_importer(fs=self, **kwargs)

    def exit(self):
        from .importer import uninstall_importer

        uninstall_importer(self)
        if hasattr(self, "fs") and self.fs is not None and hasattr(self.fs, "exit"):
            self.fs.exit()

    def __getattribute__(self, item):
        if item in {
            "__doc__",
            "__init__",
            "__module__",
            "__new__",
            "exit",
            "fs",
            "protocol",
            "storage_options_type",
            "root",
        }:
            return object.__getattribute__(self, item)

        # Otherwise pull it out of dict
        d = object.__getattribute__(self, "__dict__")
        fs = d.get("fs", None)  # fs is not immediately defined
        if item in d:
            return d[item]
        if fs is not None:
            if item in fs.__dict__:
                # attribute of instance
                return fs.__dict__[item]
            # attributed belonging to the target filesystem
            cls = type(fs)
            m = getattr(cls, item)
            if (inspect.isfunction(m) or inspect.isdatadescriptor(m)) and (not hasattr(m, "__self__") or m.__self__ is None):
                # instance method
                return m.__get__(fs, cls)
            return m  # class method or attribute
        # attributes of the superclass, while target is being set up
        return super().__getattribute__(item)


register_implementation(PythonFileSystem.protocol, PythonFileSystem)
