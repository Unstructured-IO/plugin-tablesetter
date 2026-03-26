from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import urlparse

from fastapi import HTTPException, status
from utic_public_types.plugins.v3.models import (
    PluginInvocationIODescriptor,
    PluginIOLocationType,
)


def load_descriptor_bytes(descriptor: PluginInvocationIODescriptor) -> bytes:
    if descriptor.location_type == PluginIOLocationType.INLINE:
        try:
            return base64.b64decode(descriptor.data, validate=True)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inline input data is not valid base64.",
            ) from exc

    path = _path_from_descriptor(descriptor)
    if not path.exists() or not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Input path does not exist: {path}",
        )
    return path.read_bytes()


def dump_descriptor_bytes(
    descriptor: PluginInvocationIODescriptor,
    payload: bytes,
) -> PluginInvocationIODescriptor:
    if descriptor.location_type == PluginIOLocationType.INLINE:
        return PluginInvocationIODescriptor(
            location_type=PluginIOLocationType.INLINE,
            attributes=descriptor.attributes,
            data=base64.b64encode(payload).decode("ascii"),
        )

    path = _path_from_descriptor(descriptor)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return PluginInvocationIODescriptor(
        location_type=PluginIOLocationType.PATH,
        attributes=descriptor.attributes,
        data=descriptor.data,
    )


def _path_from_descriptor(descriptor: PluginInvocationIODescriptor) -> Path:
    raw = descriptor.data.strip()
    parsed = urlparse(raw)
    if parsed.scheme in {"", "file"}:
        candidate = parsed.path if parsed.scheme == "file" else raw
        return Path(candidate).expanduser().resolve()

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported path scheme for descriptor: {parsed.scheme}",
    )
