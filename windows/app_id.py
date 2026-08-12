"""Integração do AppUserModelID da janela com a barra de tarefas do Windows."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import uuid


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, value: str) -> "_GUID":
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


class _PROPERTYKEY(ctypes.Structure):
    _pack_ = 4
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_ulong)]


class _PROPVARIANT_VALUE(ctypes.Union):
    _fields_ = [("pwszVal", ctypes.c_wchar_p), ("pointer", ctypes.c_void_p)]


class _PROPVARIANT(ctypes.Structure):
    _anonymous_ = ("value",)
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("reserved1", ctypes.c_ushort),
        ("reserved2", ctypes.c_ushort),
        ("reserved3", ctypes.c_ushort),
        ("value", _PROPVARIANT_VALUE),
    ]


_IID_IPROPERTY_STORE = _GUID.from_string("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
_PKEY_APP_USER_MODEL_ID = _PROPERTYKEY(
    _GUID.from_string("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"),
    5,
)
_VT_LPWSTR = 31


def _succeeded(hresult: int) -> bool:
    return hresult >= 0


def _initialize_com():
    ole32 = ctypes.OleDLL("ole32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None
    result = ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    return ole32, result in (0, 1)  # S_OK ou S_FALSE


def _set_store_app_id(property_store: ctypes.c_void_p, app_id: str) -> bool:
    vtable = ctypes.cast(
        property_store,
        ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)),
    ).contents
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
    set_value = ctypes.WINFUNCTYPE(
        ctypes.c_long,
        ctypes.c_void_p,
        ctypes.POINTER(_PROPERTYKEY),
        ctypes.POINTER(_PROPVARIANT),
    )(vtable[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[7])

    value = _PROPVARIANT(vt=_VT_LPWSTR, pwszVal=app_id)
    try:
        result = set_value(
            property_store,
            ctypes.byref(_PKEY_APP_USER_MODEL_ID),
            ctypes.byref(value),
        )
        if not _succeeded(result):
            return False
        return _succeeded(commit(property_store))
    finally:
        release(property_store)


def set_window_app_id(hwnd: int, app_id: str) -> bool:
    """Define ``System.AppUserModel.ID`` diretamente no HWND informado."""
    if not hwnd or not app_id:
        return False

    ole32, should_uninitialize = _initialize_com()

    property_store = ctypes.c_void_p()
    try:
        shell32 = ctypes.OleDLL("shell32")
        get_store = shell32.SHGetPropertyStoreForWindow
        get_store.argtypes = [
            ctypes.wintypes.HWND,
            ctypes.POINTER(_GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        get_store.restype = ctypes.c_long

        result = get_store(
            ctypes.wintypes.HWND(hwnd),
            ctypes.byref(_IID_IPROPERTY_STORE),
            ctypes.byref(property_store),
        )
        if not _succeeded(result) or not property_store.value:
            return False

        return _set_store_app_id(property_store, app_id)
    finally:
        if should_uninitialize:
            ole32.CoUninitialize()


def set_shortcut_app_id(shortcut_path: str, app_id: str) -> bool:
    """Persiste o mesmo AppUserModelID em um atalho ``.lnk`` existente."""
    if not shortcut_path or not app_id or not os.path.isfile(shortcut_path):
        return False

    ole32, should_uninitialize = _initialize_com()
    property_store = ctypes.c_void_p()
    try:
        shell32 = ctypes.OleDLL("shell32")
        get_store = shell32.SHGetPropertyStoreFromParsingName
        get_store.argtypes = [
            ctypes.wintypes.LPCWSTR,
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(_GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        get_store.restype = ctypes.c_long
        result = get_store(
            shortcut_path,
            None,
            2,  # GPS_READWRITE
            ctypes.byref(_IID_IPROPERTY_STORE),
            ctypes.byref(property_store),
        )
        if not _succeeded(result) or not property_store.value:
            return False
        return _set_store_app_id(property_store, app_id)
    finally:
        if should_uninitialize:
            ole32.CoUninitialize()
