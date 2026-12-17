"""Read a Data Flow deployment descriptor into typed objects.

The descriptor is the same shape the Terraform in this repository builds:
one application block plus one optional run block. Nothing here calls OCI.
"""

from __future__ import annotations

import json
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class SpecError(ValueError):
    """Raised when the descriptor cannot be read or is missing required fields."""


@dataclass(frozen=True)
class ShapeConfig:
    ocpus: float = 0.0
    memory_in_gbs: float = 0.0

    @classmethod
    def from_dict(cls, raw: object) -> "ShapeConfig":
        if raw is None:
            return cls()
        if not isinstance(raw, MappingABC):
            raise SpecError("shape_config must be an object")
        return cls(
            ocpus=float(raw.get("ocpus") or 0),
            memory_in_gbs=float(raw.get("memory_in_gbs") or 0),
        )


@dataclass(frozen=True)
class Parameter:
    name: str
    value: str


@dataclass(frozen=True)
class Application:
    display_name: str
    language: str
    spark_version: str
    file_uri: str
    driver_shape: str
    executor_shape: str
    num_executors: int
    driver_shape_config: ShapeConfig = field(default_factory=ShapeConfig)
    executor_shape_config: ShapeConfig = field(default_factory=ShapeConfig)
    logs_bucket_uri: str = ""
    warehouse_bucket_uri: str = ""
    private_endpoint_id: str = ""
    max_duration_in_minutes: int | None = None
    class_name: str = ""
    arguments: tuple[str, ...] = ()
    parameters: tuple[Parameter, ...] = ()
    configuration: Mapping[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: object) -> "Application":
        if not isinstance(raw, MappingABC):
            raise SpecError("application must be an object")
        required = ("display_name", "language", "spark_version", "file_uri", "driver_shape", "executor_shape", "num_executors")
        missing = [name for name in required if raw.get(name) in (None, "")]
        if missing:
            raise SpecError(f"application is missing {', '.join(missing)}")
        raw_parameters = raw.get("parameters") or []
        if not isinstance(raw_parameters, (list, tuple)):
            raise SpecError("parameters must be a list")
        parameters = []
        for entry in raw_parameters:
            if not isinstance(entry, MappingABC) or not str(entry.get("name") or "").strip():
                raise SpecError("every parameter needs a name")
            parameters.append(Parameter(str(entry["name"]).strip(), str(entry.get("value") or "")))
        raw_arguments = raw.get("arguments") or []
        if not isinstance(raw_arguments, (list, tuple)):
            raise SpecError("arguments must be a list")
        max_duration = raw.get("max_duration_in_minutes")
        return cls(
            display_name=str(raw["display_name"]).strip(),
            language=str(raw["language"]).strip().upper(),
            spark_version=str(raw["spark_version"]).strip(),
            file_uri=str(raw["file_uri"]).strip(),
            driver_shape=str(raw["driver_shape"]).strip(),
            executor_shape=str(raw["executor_shape"]).strip(),
            num_executors=int(raw["num_executors"]),
            driver_shape_config=ShapeConfig.from_dict(raw.get("driver_shape_config")),
            executor_shape_config=ShapeConfig.from_dict(raw.get("executor_shape_config")),
            logs_bucket_uri=str(raw.get("logs_bucket_uri") or "").strip(),
            warehouse_bucket_uri=str(raw.get("warehouse_bucket_uri") or "").strip(),
            private_endpoint_id=str(raw.get("private_endpoint_id") or "").strip(),
            max_duration_in_minutes=None if max_duration in (None, "") else int(max_duration),
            class_name=str(raw.get("class_name") or "").strip(),
            arguments=tuple(str(argument) for argument in raw_arguments),
            parameters=tuple(parameters),
            configuration=dict(raw.get("configuration") or {}),
        )

    @property
    def parameter_names(self) -> frozenset[str]:
        return frozenset(parameter.name for parameter in self.parameters)


@dataclass(frozen=True)
class Run:
    display_name: str = ""
    max_duration_in_minutes: int | None = None
    idle_timeout_in_minutes: int | None = None
    run_type: str = "BATCH"

    @classmethod
    def from_dict(cls, raw: object) -> "Run | None":
        if raw is None:
            return None
        if not isinstance(raw, MappingABC):
            raise SpecError("run must be an object")
        max_duration = raw.get("max_duration_in_minutes")
        idle_timeout = raw.get("idle_timeout_in_minutes")
        return cls(
            display_name=str(raw.get("display_name") or "").strip(),
            max_duration_in_minutes=None if max_duration in (None, "") else int(max_duration),
            idle_timeout_in_minutes=None if idle_timeout in (None, "") else int(idle_timeout),
            run_type=str(raw.get("type") or "BATCH").strip().upper(),
        )


@dataclass(frozen=True)
class Deployment:
    application: Application
    run: Run | None = None

    @classmethod
    def from_dict(cls, raw: object) -> "Deployment":
        if not isinstance(raw, MappingABC):
            raise SpecError("the descriptor must be a JSON object")
        if "application" not in raw:
            raise SpecError("the descriptor needs an application block")
        return cls(application=Application.from_dict(raw["application"]), run=Run.from_dict(raw.get("run")))


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    detail: str
    subject: str = "application"


def load_deployment(path: str | Path) -> Deployment:
    try:
        raw: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SpecError(f"descriptor not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SpecError(f"descriptor is not valid JSON: {exc}") from exc
    return Deployment.from_dict(raw)
