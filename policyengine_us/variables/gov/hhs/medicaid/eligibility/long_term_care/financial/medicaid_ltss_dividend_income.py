from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


class medicaid_ltss_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS monthly dividend income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "When gross monthly unearned income is reported, an unspecified "
        "monthly investment source is zero; annual receipts are not mixed "
        "with an actual-month gross budget. "
        "Each person's dividend income included in gross unearned income. "
        "Defaults to annual dividend_income, the same legacy-compatible "
        "source included in gross SSI unearned income, divided by twelve, "
        "unless that person reports actual monthly dividend receipts."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340"

    def formula(person, period, parameters):
        state = person.household("state_code", period)
        states = state.possible_values
        batch4_state = (
            (state == states.AZ) | (state == states.TN) | (state == states.NM)
        )
        sim = getattr(person, "simulation", None)
        branch_name = (
            getattr(sim, "branch_name", "default") if sim is not None else "default"
        )

        def _b4_rep_scoped(var_name, raw_values):
            holder = person.get_holder(var_name) if sim is not None else None
            if sim is not None:
                v_obj = sim.tax_benefit_system.variables.get(var_name)
                if v_obj is not None and (
                    (
                        v_obj.get_formula(period) is not None
                        and not _ltss_formula_returned_none(sim, holder, period)
                    )
                    or (
                        v_obj.get_formula(period) is None
                        and (
                            getattr(v_obj, "adds", None) is not None
                            or getattr(v_obj, "subtracts", None) is not None
                        )
                    )
                ):
                    return raw_values
            in_ps = (
                holder.get_input_periods(branch_name=branch_name)
                if holder is not None
                else ()
            )
            if period in in_ps or period.this_year in in_ps:
                return raw_values
            return where(
                batch4_state,
                np.full_like(raw_values, -1.0, dtype=np.float64),
                raw_values,
            )

        reported = _b4_rep_scoped(
            "medicaid_ltss_reported_dividend_income",
            person("medicaid_ltss_reported_dividend_income", period),
        )
        reported_gross = _b4_rep_scoped(
            "medicaid_ltss_reported_gross_unearned_income",
            person("medicaid_ltss_reported_gross_unearned_income", period),
        )
        use_annual = (reported == -1) & (reported_gross == -1)
        if not use_annual.any():
            return max_(reported, 0)
        annual_default = max_(
            person("dividend_income", period.this_year) / MONTHS_IN_YEAR, 0
        )
        return where(use_annual, annual_default, max_(reported, 0))
