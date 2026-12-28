from dataclasses import is_dataclass

import fsspec
import pytest


def test_storage_options_keep_the_live_target_and_forward_nested_options():
    cls = fsspec.get_filesystem_class("python")
    target = fsspec.filesystem("memory")
    assert is_dataclass(cls.storage_options_type)
    assert cls.storage_options_type(fs=target).fs is target
    target_options = {"target_protocol": "memory", "target_options": {"skip_instance_cache": True}}
    assert cls.storage_options_type(target_protocol="python", target_options=target_options).target_options == target_options


def test_target_protocol_is_not_coerced():
    cls = fsspec.get_filesystem_class("python")
    with pytest.raises((TypeError, ValueError), match="target_protocol"):
        cls(target_protocol=123)


def test_python_options_are_not_delegated_to_target():
    cls = fsspec.get_filesystem_class("python")
    fs = cls(target_protocol="file", target_options={"auto_mkdir": True}, install=False)
    assert fs.storage_options_type is cls.storage_options_type
    assert fs.fs.auto_mkdir is True


def test_python_proxy_exposes_its_own_storage_options():
    cls = fsspec.get_filesystem_class("python")
    target = fsspec.filesystem("file", auto_mkdir=True)
    fs = cls(fs=target, install=False)

    assert fs.storage_options == {"fs": target, "install": False}
    assert target.storage_options == {"auto_mkdir": True}


@pytest.mark.parametrize("target_options", [[{"password": "secret"}], {("secret",): "value"}])
def test_target_option_diagnostics_hide_nested_credentials(target_options):
    cls = fsspec.get_filesystem_class("python")
    with pytest.raises((TypeError, ValueError)) as exc:
        cls.storage_options_type(target_protocol="file", target_options=target_options)
    assert "secret" not in str(exc.value)
    error_json = getattr(exc.value, "json", None)
    if callable(error_json):
        assert "secret" not in error_json()
