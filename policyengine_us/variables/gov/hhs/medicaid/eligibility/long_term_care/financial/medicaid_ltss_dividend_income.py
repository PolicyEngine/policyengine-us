from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    sources_added_to_entered_ssi_unearned_income,
)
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
        direct_override = person("medicaid_ltss_gross_unearned_income_override", period)
        gu_direct_row = np.zeros(person.count, dtype=bool)
        ssi_u_direct_in = False
        if sim is not None:
            bn = getattr(sim, "branch_name", "default")
            gu_h = person.get_holder("medicaid_ltss_gross_unearned_income")
            mk_h = (
                person.get_holder(
                    "medicaid_ltss_gross_unearned_income_sparse_explicit_marker"
                )
                if "medicaid_ltss_gross_unearned_income_sparse_explicit_marker"
                in sim.tax_benefit_system.variables
                else None
            )
            mk2_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income_explicit_marker")
                if "medicaid_ltss_gross_unearned_income_explicit_marker"
                in sim.tax_benefit_system.variables
                else None
            )
            if mk_h is not None and period in mk_h.get_input_periods(branch_name=bn):
                gu_direct_row = np.asarray(
                    person(
                        "medicaid_ltss_gross_unearned_income_sparse_explicit_marker",
                        period,
                    ),
                    dtype=bool,
                )
            elif mk2_h is not None and period in mk2_h.get_input_periods(
                branch_name=bn
            ):
                gu_direct_row = np.asarray(
                    person(
                        "medicaid_ltss_gross_unearned_income_explicit_marker",
                        period,
                    ),
                    dtype=bool,
                )
            elif gu_h is not None and period in gu_h.get_input_periods(branch_name=bn):
                gu_direct_row = np.ones(person.count, dtype=bool)
            ssi_u_h = person.get_holder("ssi_unearned_income")
            if ssi_u_h is not None and period.this_year in ssi_u_h.get_input_periods(
                branch_name=bn
            ):
                # Dividends added to an entered ssi_unearned_income are in
                # gross unearned income, so the annual default still applies.
                ssi_u_direct_in = (
                    "dividend_income"
                    not in sources_added_to_entered_ssi_unearned_income(
                        person, period.this_year, parameters
                    )
                )
        use_annual = (
            (reported == -1)
            & (reported_gross == -1)
            & (direct_override < 0)
            & (~gu_direct_row)
            & (not ssi_u_direct_in)
        )
        if not use_annual.any():
            return max_(reported, 0)
        annual_default = max_(
            person("dividend_income", period.this_year) / MONTHS_IN_YEAR, 0
        )
        return where(use_annual, annual_default, max_(reported, 0))
