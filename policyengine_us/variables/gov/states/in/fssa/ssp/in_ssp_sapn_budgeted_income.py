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
        # PDF pages 4, 32
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=4",
    )
    documentation = (
        "Includes reduced SSI and the resident's other income before SSI "
        "eligibility disregards. When only SSI countable income is available, "
        "it approximates the other income. For special Medicaid deductions, "
        "such as sheltered workshop expenses or spousal allocations, supply "
        "the post-eligibility budget including SSI before the personal allowance. "
        "Income spreads evenly over the year unless the month's amount is entered "
        "in medicaid_ltss_reported_gross_earned_income or "
        "medicaid_ltss_reported_gross_unearned_income; enter zero when it stops. "
        "Federal SSI does not read those entries, so enter SSI by month as well "
        "if the change affects it. Give any SSI inside the unearned entry in "
        "medicaid_ltss_ssi_income, so that it counts once."
    )

    def formula(person, period, parameters):
        # PM 3405.00.00 budgets the income expected in the month itself, so
        # an amount entered for the month replaces a twelfth of the year.
        month_earned = person("medicaid_ltss_reported_gross_earned_income", period)
        month_unearned = person("medicaid_ltss_reported_gross_unearned_income", period)
        earned_entered = month_earned >= 0
        unearned_entered = month_unearned >= 0
        # 405 IAC 2-3-21(1) restores income disregarded for eligibility.
        earned = where(
            earned_entered,
            month_earned,
            max_(person("ssi_earned_income", period), 0),
        )
        sources = ssi_gross_unearned_sources(parameters, period)
        annual_unearned = max_(add(person, period.this_year, sources), 0)
        # The month's unearned entry can include SSI, which is added below.
        entry_ssi = max_(person("medicaid_ltss_ssi_income", period), 0)
        unearned = where(
            unearned_entered,
            max_(month_unearned - entry_ssi, 0),
            annual_unearned / MONTHS_IN_YEAR,
        )
        gross = earned + unearned
        # A VA allowance comes off only the income that includes it, which is
        # the month's unearned entry or else the annual veterans benefits. It
        # cannot reduce earnings or an unrelated pension.
        veterans = max_(person("veterans_benefits", period), 0)
        aid_limit = where(unearned_entered, unearned, veterans)
        aid = person("medicaid_ltss_va_aid_and_attendance_income", period)
        non_income = max_(person("medicaid_ltss_excluded_non_income", period), 0)
        excluded = min_(unearned, non_income + clip(aid, 0, aid_limit))
        other = where(
            earned_entered | unearned_entered | (gross > 0),
            gross - excluded,
            person("ssi_countable_income_monthly", period),
        )
        return person("ssi", period) + max_(other, 0)
