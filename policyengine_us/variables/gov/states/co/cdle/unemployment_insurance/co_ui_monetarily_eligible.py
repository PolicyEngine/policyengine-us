from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class co_ui_monetarily_eligible(Variable):
    documentation = """
    Monetary eligibility for Colorado regular Unemployment Insurance: the
    base-period wage tests of C.R.S. § 8-73-107(1)(e) and, for a claimant paid
    in an earlier benefit year, the § 8-73-107(2) test of wages earned since
    that year began (co_ui_meets_requalifying_test). The second test bars
    payment; it is not a condition for setting up a benefit year
    (§ 8-70-111(2)(a)).

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, highest and second-highest quarter wages,
    and the highest two consecutive quarters' wages must meet the necessary
    conditions listed in the _ui_wage_records module docstring. This is an
    input-consistency check, not a statutory test. Both quarter inputs are
    required, and second-highest quarter wages equal high-quarter wages when
    two quarters tie.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Colorado Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://olls.info/crs/crs2026-title-08.pdf#page=1333",
        "https://olls.info/crs/crs2026-title-08.pdf#page=1334",
        # § 8-70-111
        "https://olls.info/crs/crs2026-title-08.pdf#page=1250",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.eligibility
        base_period_wages = person("co_ui_base_period_wages", period)
        wba = person("co_ui_weekly_benefit_amount", period)
        wage_record_fits = ui_wage_record_fits(
            base_period_wages,
            person("co_ui_high_quarter_wages", period),
            second_high_quarter_wages=person("co_ui_second_high_quarter_wages", period),
            highest_two_consecutive_quarter_wages=person(
                "co_ui_highest_consecutive_two_quarter_wages", period
            ),
        )
        # § 8-73-107(1)(e): the greater of the wage floor and 40 times WBA.
        meets_base_period_test = base_period_wages >= max_(
            p.min_base_period_wages, p.wba_multiplier * wba
        )
        return (
            wage_record_fits
            & meets_base_period_test
            & person("co_ui_meets_requalifying_test", period)
        )
