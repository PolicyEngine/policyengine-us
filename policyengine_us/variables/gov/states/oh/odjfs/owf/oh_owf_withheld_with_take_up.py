from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


def payment_entered(spm_unit, name, period):
    """Identify explicit zeros as well as positive payments in sparse inputs."""
    sim = spm_unit.simulation
    if not has_input_for_period(sim, name, period):
        return np.zeros(spm_unit.count, dtype=bool)
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("spm_units", {})
    # A replacement array covers the whole population, even its zeros.
    replacements = getattr(sim.get_holder(name), "_ltss_set_inputs", ())
    branches = sim._get_visible_branch_names()
    if len(rows) != spm_unit.count or any(
        branch in branches and entered.contains(period)
        for branch, entered in replacements
    ):
        return np.ones(spm_unit.count, dtype=bool)
    entered = []
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            year = period.start.year
            value = value.get(str(period), value.get(year, value.get(str(year))))
        entered.append(value is not None)
    # Without matching records the array itself is the only evidence.
    if not any(entered):
        return np.ones(spm_unit.count, dtype=bool)
    return np.asarray(entered) | (spm_unit(name, period) != 0)


def calculated_owf_units(spm_unit, year, parameters):
    """Ohio participants whose annual payment is calculated under active TANF."""
    ohio = spm_unit.household("state_code", year) == StateCode.OH
    if (
        not ohio.any()
        or parameters(year).gov.hhs.tanf.abolish_tanf
        or _payment_decides(
            spm_unit, year, (), parameters, ("tanf", "tanf_if_takes_up", "oh_owf")
        )
    ):
        return np.zeros_like(ohio)
    return (
        ohio
        & spm_unit("takes_up_tanf_if_eligible", year)
        & ~payment_entered(spm_unit, "tanf", year)
        & ~payment_entered(spm_unit, "tanf_if_takes_up", year)
    )


class oh_owf_withheld_with_take_up(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.OH
    label = "Participating Ohio Works First family with a withheld grant"
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-40",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:4-2-02",
        "https://www.ecfr.gov/current/title-45/section-233.20#p-233.20(a)(3)(viii)(D)",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(b)(7)",
    )
    documentation = (
        "OAC 5101:4-2-02(A)(4) and 45 CFR 233.20(a)(3)(viii)(D) preserve "
        "recipient status for withheld aid. See 7 CFR 245.6(b)(7)-(8) for "
        "school meal categorical eligibility."
    )

    def formula_2025_01_01(spm_unit, period, parameters):
        participating = calculated_owf_units(spm_unit, period, parameters)
        withheld = np.zeros_like(participating)
        if participating.any():
            for month in period.get_subperiods(MONTH):
                calculated = participating & ~payment_entered(spm_unit, "oh_owf", month)
                if calculated.any():
                    withheld = withheld | (
                        calculated & spm_unit("oh_owf_grant_withheld", month)
                    )
        return withheld
