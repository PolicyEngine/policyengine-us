from policyengine_us.model_api import *


class mt_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Montana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2105: base period wages must be (1) at least 1 1/2 times
        # high quarter wages and at least 7% of the average annual wage, or
        # (2) at least 50% of the average annual wage.
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        meets_high_quarter_test = (
            base_period_wages
            >= p.eligibility.bpw_to_hqw_multiplier * high_quarter_wages
        )
        meets_minimum_wages = (
            base_period_wages >= p.eligibility.min_bpw_aaw_share * p.average_annual_wage
        )
        meets_alternative_test = (
            base_period_wages
            >= p.eligibility.alternative_bpw_aaw_share * p.average_annual_wage
        )
        return (meets_high_quarter_test & meets_minimum_wages) | meets_alternative_test
