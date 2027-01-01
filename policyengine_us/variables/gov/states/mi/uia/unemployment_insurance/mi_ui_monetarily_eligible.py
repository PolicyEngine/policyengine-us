from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class mi_ui_monetarily_eligible(Variable):
    """Michigan UI monetary eligibility under MCL 421.46(b) and (c).
    Claimants must have sufficient wages in at least one quarter and meet
    either the regular high-quarter ratio test or the alternate earnings
    qualifier. The regular test implies wages in more than one quarter;
    the alternate test expressly requires at least two quarters with wages.
    A claimant paid in the prior benefit year must also meet subsection (c)'s
    requalifying test, in mi_ui_meets_requalifying_test.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Michigan Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46",
        "https://www.michigan.gov/en/leo/bureaus-agencies/uia/tools/publications/eligibility-requirements",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.eligibility
        high_quarter_wages = person("mi_ui_high_quarter_wages", period)
        base_period_wages = person("mi_ui_base_period_wages", period)
        quarters_with_wages = person("mi_ui_quarters_with_wages", period)
        meets_high_quarter_minimum = high_quarter_wages >= p.min_high_quarter_wages
        meets_quarters = quarters_with_wages >= p.min_quarters_with_wages
        regular_test = reaches_multiple(
            whole_cents(base_period_wages),
            p.min_total_wages_multiplier,
            whole_cents(high_quarter_wages),
        )
        alternate_test = base_period_wages >= (
            p.alternate_wages_multiplier * p.state_average_weekly_wage
        )
        return (
            meets_high_quarter_minimum
            & meets_quarters
            & (regular_test | alternate_test)
            & person("mi_ui_meets_requalifying_test", period)
        )
