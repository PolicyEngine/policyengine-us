from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class ak_ui_monetarily_eligible(Variable):
    """Alaska UI monetary eligibility under AS 23.20.350.

    The formula also rejects wage inputs that no real base period could
    produce: base-period wages, high-quarter wages and the number of quarters
    with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring, for a base period of up to eight
    quarters. AS 23.20.376(a) can extend the four-quarter base period by up to
    four quarters. This is an input-consistency check, not a statutory test.
    High-quarter wages left at zero make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Alaska UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = ("https://www.akleg.gov/basis/statutes.asp#23.20.350",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        wages = person("ak_ui_base_period_wages", period)
        adjusted = person("ak_ui_adjusted_base_period_wages", period)
        quarters = person("ak_ui_quarters_with_wages", period)
        # AS 23.20.376(a) extends the base period a quarter for each quarter of
        # incapacity, up to four, and 8 AAC 85.075(b)(5) adds each extension
        # quarter's wages to the matching base-period quarter. Allowing eight
        # quarters keeps the check valid whether the inputs count calendar
        # quarters or the combined ones.
        wage_record_fits = ui_wage_record_fits(
            wages,
            person("ak_ui_high_quarter_wages", period),
            quarters_with_wages=quarters,
            max_base_period_quarters=8,
        )
        return (
            wage_record_fits
            & (wages >= p.min_base_period_wages)
            & (quarters >= p.min_quarters)
            & (adjusted >= p.min_base_period_wages)
        )
