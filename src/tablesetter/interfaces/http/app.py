from __future__ import annotations

import logging
from collections.abc import Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response, status
from utic_public_types.plugins.v3.models import (
    PluginAPIVersion,
    PluginInvocationInput,
    PluginInvocationOutput,
    PluginIOItemCardinality,
    PluginIOTypeDescriptor,
    PluginMetadataOutput,
    UnstructuredPluginSignature,
)

from tablesetter import __version__
from tablesetter.app.settings import TransformSettings
from tablesetter.app.transform import transform_json_bytes
from tablesetter.build_info import get_build_info
from tablesetter.interfaces.http.io import dump_descriptor_bytes, load_descriptor_bytes
from tablesetter.interfaces.http.schemas import TableSetterInvocationSettings

PLUGIN_IDENTIFIER = f"tablesetter-v{__version__}"
PLUGIN_API_VERSION = PluginAPIVersion.v20251124
INPUT_NAME = "input"
OUTPUT_NAME = "output"
UTIC_ELEMENTS_COMPATIBILITY = "/structured/text/json/utic-elements"
BASE_DEVELOPER_TAGS = ["tables", "html", "utic-elements"]
LOGGER = logging.getLogger("tablesetter.http")

SIGNATURE = UnstructuredPluginSignature(
    plugin_api_version=PLUGIN_API_VERSION,
    inputs=[
        PluginIOTypeDescriptor(
            name=INPUT_NAME,
            compatibility_specifier=UTIC_ELEMENTS_COMPATIBILITY,
            cardinality=PluginIOItemCardinality.EXACTLY_ONE,
        )
    ],
    outputs=[
        PluginIOTypeDescriptor(
            name=OUTPUT_NAME,
            compatibility_specifier=UTIC_ELEMENTS_COMPATIBILITY,
            cardinality=PluginIOItemCardinality.EXACTLY_ONE,
        )
    ],
)


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        build_info = get_build_info()
        LOGGER.info(
            "Starting Table Setter plugin identifier=%s build_ref=%s image_ref=%s "
            "source_hash=%s worktree=%s",
            PLUGIN_IDENTIFIER,
            build_info.build_ref or "unset",
            build_info.image_ref or "unset",
            build_info.source_hash or "unset",
            build_info.worktree_status or "unset",
        )
        yield

    app = FastAPI(
        title="Table Setter Plugin",
        version="3",
        summary="Unstructured plugin that projects detached HTML table headers into later chunks.",
        lifespan=lifespan,
    )

    @app.get("/metadata", response_model=PluginMetadataOutput)
    def get_metadata() -> PluginMetadataOutput:
        build_info = get_build_info()
        return PluginMetadataOutput(
            api_version=PLUGIN_API_VERSION,
            identifier=PLUGIN_IDENTIFIER,
            developer_tags=build_info.developer_tags(BASE_DEVELOPER_TAGS),
        )

    @app.get("/v3/id")
    def get_plugin_id() -> str:
        return PLUGIN_IDENTIFIER

    @app.get("/v3/encryption")
    def get_encryption() -> Response:
        return Response(status_code=status.HTTP_404_NOT_FOUND)

    @app.get("/v3/settings")
    def get_settings() -> dict:
        return TableSetterInvocationSettings.model_json_schema()

    @app.get("/v3/ready")
    def ready() -> Response:
        return Response(status_code=status.HTTP_200_OK)

    @app.post("/v3/check")
    def check() -> Response:
        return Response(status_code=status.HTTP_200_OK)

    @app.get("/v3/schema", response_model=UnstructuredPluginSignature)
    def get_schema() -> UnstructuredPluginSignature:
        return SIGNATURE

    @app.post("/v3/invoke", response_model=PluginInvocationOutput)
    def invoke(payload: PluginInvocationInput) -> PluginInvocationOutput:
        settings = TableSetterInvocationSettings.model_validate(payload.invocation_settings)
        input_descriptor = _require_descriptor(payload.input_descriptors, INPUT_NAME, "input")
        output_descriptor = _require_descriptor(payload.output_descriptors, OUTPUT_NAME, "output")

        try:
            source_bytes = load_descriptor_bytes(input_descriptor)
            transformed = transform_json_bytes(
                source_bytes,
                settings=TransformSettings(modify_text=settings.modify_text),
            )
            output = dump_descriptor_bytes(output_descriptor, transformed)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        return PluginInvocationOutput(
            usage=[],
            status_code=status.HTTP_200_OK,
            status_code_text="OK",
            output={OUTPUT_NAME: output},
        )

    return app


app = create_app()


def main() -> None:
    import uvicorn

    uvicorn.run(
        "tablesetter.interfaces.http.app:app",
        host="0.0.0.0",
        port=8000,
    )


def _require_descriptor(
    descriptors: Mapping[str, object],
    name: str,
    kind: str,
):
    descriptor = descriptors.get(name)
    if descriptor is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invocation is missing required {kind} descriptor '{name}'.",
        )
    return descriptor
