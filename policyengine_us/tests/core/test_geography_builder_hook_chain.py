"""The geography builder wrappers stay outside the LTCI builder wrappers.

``preprocess_situation`` calls ``_install_ltci_multidim_hook`` again for a
situation with LTCI multi-dimensional axes. That installer re-wraps any
builder that lacks its marker attribute, so the geography wrappers carry
the markers of the builders they wrap.
"""

from policyengine_core.simulations.simulation import Simulation as CoreSimulation
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_us import system

_BUILDERS = (
    (SimulationBuilder, "build_from_entities"),
    (SimulationBuilder, "build_from_variables"),
    (CoreSimulation, "build_from_dataset"),
)


def _builder_chain():
    return tuple(getattr(owner, name, None) for owner, name in _BUILDERS)


def test_runtime_ltci_install_leaves_the_builder_chain_unchanged():
    before = _builder_chain()
    try:
        system._install_ltci_multidim_hook()
        after = _builder_chain()
    finally:
        for (owner, name), method in zip(_BUILDERS, before):
            if method is not None:
                setattr(owner, name, method)
    assert after == before


def test_geography_wrappers_carry_the_ltci_markers():
    assert SimulationBuilder.build_from_entities._clears_ltci_multidim
    assert SimulationBuilder.build_from_variables._tracks_ltss_csra_build


def test_geography_wrappers_sit_outside_the_ltci_wrappers():
    for method in (
        SimulationBuilder.build_from_entities,
        SimulationBuilder.build_from_variables,
    ):
        assert method.__code__.co_filename.endswith("block_resolver.py")
        assert method.__wrapped__.__code__.co_filename.endswith("system.py")
