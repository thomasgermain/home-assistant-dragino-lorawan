"""Supported Dragino models and their official catalog coverage."""

from dragino_lorawan import CPL03LB, LDS02, LHT65, LT22222, LWL02, DraginoDevice

MODELS: tuple[type[DraginoDevice], ...] = (
    LHT65,
    LDS02,
    LWL02,
    CPL03LB,
    LT22222,
)
CATALOG_MODELS = [(stack, model) for model in MODELS for stack in model.identifiers]
