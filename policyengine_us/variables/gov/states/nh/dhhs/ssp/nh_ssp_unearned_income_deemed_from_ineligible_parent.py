from policyengine_core.periods import instant

from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)


# He-W 652.03(f)-(h) was readopted effective April 4, 2012.
_ANB_PARENTAL_DEEMING_START = instant("2012-04-04")


class nh_ssp_unearned_income_deemed_from_ineligible_parent(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire adult assistance income deemed from ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    documentation = (
        "Monthly parental deeming to blind children under He-W 652.03(f)-(h). "
        "Verified court-ordered child and spousal support reduce parental earnings."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        allocations = person(
            "ssi_ineligible_child_allocation_monthly", period
        ) * person("nh_ssp_ineligible_child", period)
        if period.start < _ANB_PARENTAL_DEEMING_START:
            return ssi_parental_deemed_income(person, period, parameters, allocations)

        year = period.this_year
        immigration_status = person("immigration_status", year)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        recipients = (
            person("is_blind", year)
            & person("is_child", year)
            & (is_citizen | person("is_ssi_qualified_noncitizen", year))
        )
        # He-W 652.03(f)(2)(a) and 606.74(a)(1)-(2) deduct verified
        # court-ordered support from combined parental earnings.
        support = max_(
            add(person, period, ["child_support_expense", "alimony_expense"]), 0
        )
        return ssi_parental_deemed_income(
            person,
            period,
            parameters,
            allocations,
            recipients=recipients,
            parental_earned_income_deduction=support,
        )
