from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    entered_ssi_unearned_income_mask,
    ltss_reported_unearned_income,
    sources_added_to_entered_ssi_unearned_income,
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
        sim = getattr(person, "simulation", None)
        restores_dividends = (
            "dividend_income"
            in sources_added_to_entered_ssi_unearned_income(
                person, period.this_year, parameters
            )
        )
        reported = ltss_reported_unearned_income(
            person,
            period,
            "medicaid_ltss_reported_dividend_income",
            assessment_month_only=(
                entered_ssi_unearned_income_mask(person, period.this_year)
                if restores_dividends
                else False
            ),
        )
        reported_gross = ltss_reported_unearned_income(
            person, period, "medicaid_ltss_reported_gross_unearned_income"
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
                ssi_u_direct_in = not restores_dividends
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
