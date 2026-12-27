from policyengine_us.system import system
from policyengine_us.model_api import STATES


def _is_geographic_defined_for(defined_for: str) -> bool:
    return defined_for in STATES or defined_for.startswith("in_")


def _state_prefix(name):
    for state in STATES:
        if name.startswith(f"{state.lower()}_"):
            return state
    return None


def test_input_variables_do_not_use_non_geographic_defined_for():
    invalid = {
        name: variable.defined_for
        for name, variable in system.variables.items()
        if variable.is_input_variable()
        and variable.defined_for is not None
        and not _is_geographic_defined_for(variable.defined_for)
    }

    assert invalid == {}


def test_input_variables_do_not_use_formulas_adds_or_subtracts():
    invalid = {
        name: {
            "formulas": bool(getattr(variable, "formulas", None)),
            "adds": bool(getattr(variable, "adds", None)),
            "subtracts": bool(getattr(variable, "subtracts", None)),
        }
        for name, variable in system.variables.items()
        if variable.is_input_variable()
        and (
            getattr(variable, "formulas", None)
            or getattr(variable, "adds", None)
            or getattr(variable, "subtracts", None)
        )
    }

    assert invalid == {}


def test_legacy_marketplace_coverage_is_not_active_input_variable():
    legacy_variable = system.variables["has_marketplace_health_coverage"]
    assert not legacy_variable.is_input_variable()
    assert legacy_variable.formulas
    assert system.variables[
        "has_marketplace_health_coverage_at_interview"
    ].is_input_variable()
    assert system.variables["takes_up_aca_if_eligible"].is_input_variable()
    unsub = system.variables["takes_up_unsubsidized_aca_marketplace"]
    assert unsub.is_input_variable()
    assert unsub.default_value is True
    assert not system.variables["enrolls_in_aca_marketplace"].is_input_variable()
    assert not system.variables["effective_takes_up_aca"].is_input_variable()
    assert system.variables["aca_take_up_draw"].is_input_variable()
    assert system.variables["aca_take_up_draw"].default_value == -1.0
    assert system.variables["aca_take_up_reference_probability"].is_input_variable()
    assert system.variables[
        "aca_take_up_reference_net_premium_share"
    ].is_input_variable()
    assert system.variables["aca_take_up_reference_coshare"].is_input_variable()


def test_service_connected_disabled_veteran_is_an_input_variable():
    # The web app's household builder offers only input variables, so a
    # default formula here would hide the any-rating flag from its users.
    variable = system.variables["is_service_connected_disabled_veteran"]
    assert variable.is_input_variable()
    assert variable.default_value is False


def test_state_input_variables_match_state_defined_for():
    invalid = {
        name: variable.defined_for
        for name, variable in system.variables.items()
        if variable.is_input_variable()
        and _state_prefix(name) is not None
        and variable.defined_for in STATES
        and variable.defined_for != _state_prefix(name)
    }

    assert invalid == {}
