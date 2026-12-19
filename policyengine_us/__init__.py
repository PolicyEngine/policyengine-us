"""
This file defines our country's tax and benefit system.

A tax and benefit system is the higher-level instance in PolicyEngine.
Its goal is to model the legislation of a country.
Basically a tax and benefit system contains simulation variables (source code) and legislation parameters (data).

See https://openfisca.org/doc/key-concepts/tax_and_benefit_system.html
"""

import sys as _sys

_limit_before_import = _sys.getrecursionlimit()

from importlib import metadata as _metadata

from policyengine_us.system import (
    CountryTaxBenefitSystem,
    Simulation,
    Microsimulation,
    IndividualSim,
)

# Deep formula chains exceed 1,000 frames (#12317). Before 0.20.1, Jedi set
# 3,000 at import, even when the caller had already chosen a higher limit.
_RECURSION_LIMIT_FLOOR = 3_000


def _ensure_recursion_limit(recorded: int) -> None:
    current = _sys.getrecursionlimit()
    _sys.setrecursionlimit(max(recorded, current, _RECURSION_LIMIT_FLOOR))


_ensure_recursion_limit(_limit_before_import)

try:
    __version__ = _metadata.version("policyengine-us")
except _metadata.PackageNotFoundError:
    # Imported from a source tree with no installed distribution metadata.
    __version__ = "0.0.0"
