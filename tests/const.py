"""Supported Dragino models and their official catalog coverage."""

from dragino_lorawan import (
    CPL03LB,
    DDS45LB,
    LDDS75,
    LDS02,
    LHT52,
    LHT65,
    LHT65N,
    LSE01,
    LT22222L,
    LWL02,
    DraginoDevice,
)

MODELS: tuple[type[DraginoDevice], ...] = (
    LHT65,
    LHT65N,
    LHT52,
    LDS02,
    LWL02,
    CPL03LB,
    LDDS75,
    DDS45LB,
    LSE01,
    LT22222L,
)
CATALOG_MODELS = [(stack, model) for model in MODELS for stack in model.identifiers]
