"""
This file defines our country's tax and benefit system.

A tax and benefit system is the higher-level instance in PolicyEngine.
Its goal is to model the legislation of a country.
Basically a tax and benefit system contains simulation variables (source code) and legislation parameters (data).

See https://openfisca.org/doc/key-concepts/tax_and_benefit_system.html
"""

from importlib import metadata as _metadata

from policyengine_us.system import (
    CountryTaxBenefitSystem,
    Simulation,
    Microsimulation,
    IndividualSim,
)

try:
    __version__ = _metadata.version("policyengine-us")
except _metadata.PackageNotFoundError:
    # Imported from a source tree with no installed distribution metadata.
    __version__ = "0.0.0"
