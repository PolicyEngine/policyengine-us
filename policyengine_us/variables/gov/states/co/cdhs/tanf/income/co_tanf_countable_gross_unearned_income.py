from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_countable_child_support import (
    support_decisions,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_current_child_support_received import (
    cents,
)


class co_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF countable gross unearned income"
    documentation = "An entered annual total already includes the applicable child support adjustment."
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        gross_unearned = other_unearned_income(spm_unit, period, parameters)
        entered, amount = annual_entry(
            spm_unit, "co_tanf_countable_child_support", period
        )
        final = support_decisions(spm_unit, period, parameters)[1]
        return gross_unearned + where(entered, amount, final)


def annual_entry(spm_unit, name, period):
    """Separate explicit zeros from Core's padding for the same budget year."""
    simulation = spm_unit.simulation
    if not has_input_for_period(simulation, name, period):
        return np.zeros(spm_unit.count, dtype=bool), 0
    amount = cents(spm_unit(name, period))
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("spm_units", {})
    writes = getattr(simulation.get_holder(name), "_ltss_set_inputs", ())
    # A whole array supplied after construction replaces every original row.
    if not rows or (simulation.branch_name, period) in writes:
        return np.ones(spm_unit.count, dtype=bool), amount
    entered = []
    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = next(
                (v for key, v in value.items() if str(key) == str(period)), None
            )
        elif default and str(default) != str(period):
            value = None
        entered.append(value is not None)
    if not any(entered):
        return np.ones(spm_unit.count, dtype=bool), amount
    # Axes repeat the situation. Core appends unlisted units after listed ones.
    if not situation.get("axes"):
        entered.extend([False] * (spm_unit.count - len(entered)))
    return np.tile(entered, spm_unit.count // len(entered)) | (amount != 0), amount


def other_unearned_income(spm_unit, period, parameters):
    sources = parameters(period).gov.states.co.cdhs.tanf.income.unearned
    amounts = [cents(spm_unit.members(source, period)) for source in sources]
    return spm_unit.sum(np.sum(amounts, axis=0, dtype=np.float64))
