from policyengine_us.model_api import *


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
        reported = person("medicaid_ltss_reported_dividend_income", period)
        reported_gross = person("medicaid_ltss_reported_gross_unearned_income", period)
        sim = getattr(person, "simulation", None)
        bn = getattr(sim, "branch_name", "default")
        gu_direct_row = np.zeros(person.count, dtype=bool)
        if sim is not None:
            gu_h = person.get_holder("medicaid_ltss_gross_unearned_income")
            gu_m_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income_explicit_marker")
                if "medicaid_ltss_gross_unearned_income_explicit_marker"
                in sim.tax_benefit_system.variables
                else None
            )
            gu_m_in = gu_m_h is not None and (
                period in set(gu_m_h.get_input_periods(branch_name=bn))
            )
            if gu_m_in:
                gu_direct_row = np.asarray(
                    person(
                        "medicaid_ltss_gross_unearned_income_explicit_marker", period
                    ),
                    dtype=bool,
                )
            elif gu_h is not None and (
                period in set(gu_h.get_input_periods(branch_name=bn))
            ):
                gu_direct_row = np.ones(person.count, dtype=bool)
        use_annual = (reported == -1) & (reported_gross == -1) & (~gu_direct_row)
        if not use_annual.any():
            return max_(reported, 0)
        annual_default = max_(
            person("dividend_income", period.this_year) / MONTHS_IN_YEAR, 0
        )
        return where(use_annual, annual_default, max_(reported, 0))
