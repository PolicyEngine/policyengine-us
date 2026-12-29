from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    full_benefit_medicaid_enrolled,
)


class medicare_part_d_full_benefit_dual_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Enrolled in Medicare Part D and full-benefit Medicaid this month"
    documentation = (
        "Count a person with Part D drug coverage and full Title XIX benefits "
        "in the same month under 42 U.S.C. 1396u-5(c)(6). A Medicare Savings "
        "Program alone does not qualify. From 2015, count only covered "
        "Medicaid months, including partial spenddown months. Earlier years "
        "use reported annual Medicaid enrollment. Supply monthly values "
        "directly for part-year Part D coverage or agency determinations."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396u-5#c_6",
        "https://www.cms.gov/files/document/statephaseddownbillingguide.pdf#page=3",
    )

    def formula_2006(person, period, parameters):
        year = period.this_year
        part_d = person("medicare_part_d_enrolled", year)
        if not part_d.any():
            return part_d
        dual = part_d & full_benefit_medicaid_enrolled(person, year)
        if year.start.year < FIRST_MODELED_YEAR or not dual.any():
            return dual

        return dual & person("medicaid_covered_in_month_if_enrolled", period)
