from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_earnings_precision import (
    exact_earned_sources,
    wage_limited_pretax_premiums,
)


class medicaid_ltss_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly work income before Medicaid LTSS income "
        "exclusions or qualified income trust deposits. Defaults to one "
        "twelfth of the annual SSI earnings base before the federal "
        "self-employment deduction or spousal deeming. A nonnegative "
        "medicaid_ltss_reported_gross_earned_income supplies the actual "
        "month's amount for that person, including work income outside "
        "those sources. Unspecified people retain the annual-source "
        "default independently of other people's monthly reports. Each "
        "spouse reports their own income; the model combines it when "
        "couple budgeting applies."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
        reported = person("medicaid_ltss_reported_gross_earned_income", period)
        use_annual = reported == -1
        if not use_annual.any():
            return max_(reported, 0)
        year = period.this_year
        annual_earnings = annual_input(person, year, "ssi_earned_income")
        if annual_earnings is None:
            # Sum the source amounts before any SSI self-employment deduction
            # or monthly conversion. A float32 annual sum can cross the limit.
            sources = parameters(year).gov.ssa.ssi.income.sources.earned
            annual_earnings = exact_earned_sources(person, year, sources)
            if "employment_income" in sources:
                annual_earnings -= wage_limited_pretax_premiums(person, year)
        annual_default = max_(annual_earnings / MONTHS_IN_YEAR, 0)
        return where(
            use_annual, np.asarray(annual_default, dtype=float), max_(reported, 0)
        )
