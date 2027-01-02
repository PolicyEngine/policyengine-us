"""The web API publishes every variable's default as JSON, which has no infinity."""

import math

from policyengine_us.system import system


def test_number_defaults_are_finite():
    not_finite = [
        name
        for name, variable in system.variables.items()
        if variable.value_type is float and not math.isfinite(variable.default_value)
    ]
    assert not_finite == []
