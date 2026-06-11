from __future__ import annotations

import inspect

from pydantic import BaseModel

from . import models

_patched = False


def patch_validation_aliases() -> None:
    global _patched
    if _patched:
        return

    every: list[type[BaseModel]] = [
        obj
        for _, obj in inspect.getmembers(models, inspect.isclass)
        if issubclass(obj, BaseModel) and obj is not BaseModel
    ]

    for obj in every:
        for field in obj.model_fields.values():
            if field.serialization_alias and field.validation_alias is None:
                field.validation_alias = field.serialization_alias
        obj.model_config["validate_by_name"] = True
        obj.model_config["validate_by_alias"] = True

    # Parents inline their children's core schema, so a naive rebuild keeps the stale
    # child schema. Drop every cached schema first, then rebuild so each parent re-reads
    # its children with the new validation aliases applied.
    for obj in every:
        obj.__pydantic_complete__ = False
        try:
            delattr(obj, "__pydantic_core_schema__")
        except AttributeError:
            pass
    for obj in every:
        obj.model_rebuild(force=True)

    _patched = True
