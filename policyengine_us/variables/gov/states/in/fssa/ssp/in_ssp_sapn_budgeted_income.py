from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)


class in_ssp_sapn_budgeted_income(Variable):
    value_type = float
    entity = Person
    label = "Indiana SAPN monthly budgeted income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-7-1-1",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-21",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=32",
    )
    documentation = (
        "Includes reduced SSI and the resident's other income before SSI "
        "eligibility disregards. When only SSI countable income is available, "
        "it approximates the other income. For special Medicaid deductions, "
        "such as sheltered workshop expenses or spousal allocations, supply "
        "the post-eligibility budget including SSI before the personal allowance."
    )

    def formula(person, period, parameters):
        year = period.this_year
        # 405 IAC 2-3-21(1) restores income disregarded for eligibility.
        earned = max_(person("ssi_earned_income", year), 0)
        sources = ssi_gross_unearned_sources(parameters, period)
        unearned = max_(add(person, year, sources), 0) / MONTHS_IN_YEAR
        gross = earned / MONTHS_IN_YEAR + unearned
        # A separately reported monthly LTSS exclusion cannot reduce
        # earnings or remove VA income absent from this annual budget.
        veterans = max_(person("veterans_benefits", year), 0) / MONTHS_IN_YEAR
        aid = person("medicaid_ltss_va_aid_and_attendance_income", period)
        non_income = max_(person("medicaid_ltss_excluded_non_income", period), 0)
        excluded = min_(unearned, non_income + clip(aid, 0, veterans))
        other = where(
            gross > 0,
            gross - excluded,
            person("ssi_countable_income_monthly", period),
        )
        return person("ssi", period) + max_(other, 0)
