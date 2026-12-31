"""Ensure baseline simulations skip structural reform application (#11106).

When no ``gov.contrib`` structural reform parameter is active on the baseline
system, ``create_structural_reforms_from_parameters`` must return ``None`` so
``Simulation.__init__`` does not call ``apply_reform``.
"""

from policyengine_us import Simulation
from policyengine_us.reforms import create_structural_reforms_from_parameters
from policyengine_us.system import system


def test_baseline_structural_reforms_returns_none():
    assert (
        create_structural_reforms_from_parameters(system.parameters, "2026-01-01")
        is None
    )


def test_baseline_simulation_skips_apply_reform(monkeypatch):
    def fail_apply_reform(self, reform):
        raise AssertionError(
            f"Baseline Simulation.__init__ unexpectedly called apply_reform({reform!r})"
        )

    monkeypatch.setattr(Simulation, "apply_reform", fail_apply_reform)

    sim = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 30}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2026": "MI"},
                }
            },
        }
    )
    assert sim.calculate("mi_surtax", 2026)[0] == 0
