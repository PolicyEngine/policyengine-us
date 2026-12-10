from policyengine_us.model_api import *


class mt_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Montana UI full weeks of benefit entitlement"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2204: the weeks come from the table line that includes
        # the ratio of total base period earnings to high quarter earnings.
        # The statute keys weeks to this ratio only, not to the state
        # unemployment rate.
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.mba
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        has_high_quarter_wages = high_quarter_wages > 0
        wage_ratio = np.divide(
            base_period_wages,
            high_quarter_wages,
            out=np.zeros_like(base_period_wages),
            where=has_high_quarter_wages,
        )
        # Without high quarter wages there is no ratio and no table line.
        return where(has_high_quarter_wages, p.max_weeks.calc(wage_ratio), 0)
