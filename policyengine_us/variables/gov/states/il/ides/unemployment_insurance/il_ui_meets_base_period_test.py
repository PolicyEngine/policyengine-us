from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class il_ui_meets_base_period_test(Variable):
    documentation = """
    Meets the 820 ILCS 405/500(E) base-period wage tests
    (il_ui_meets_wage_tests) with a possible wage record.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period, high-quarter and second-highest quarter wages
    must meet the necessary conditions listed in the _ui_wage_records module
    docstring. This is an input-consistency check, not a statutory test.
    High-quarter wages left at zero make the claimant ineligible.
    Second-highest quarter wages left at zero while base-period wages exceed
    high-quarter wages also make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Meets the Illinois UI base-period test with a possible wage record"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=1",
    )

    def formula_2026(person, period, parameters):
        wage_record_fits = ui_wage_record_fits(
            person("il_ui_base_period_wages", period),
            person("il_ui_high_quarter_wages", period),
            second_high_quarter_wages=person("il_ui_second_high_quarter_wages", period),
        )
        return wage_record_fits & person("il_ui_meets_wage_tests", period)
