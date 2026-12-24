from policyengine_us.model_api import *


class il_ui_prior_average_weekly_wage(Variable):
    documentation = """
    Insured wages in the two highest quarters divided by 26, rounded to the
    nearest dollar, with an exact half rounded up (820 ILCS 405/401(I)(B)(2)).
    """

    value_type = float
    entity = Person
    label = "Illinois UI prior average weekly wage"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_meets_base_period_test"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=1",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.wba
        high_quarter = person("il_ui_high_quarter_wages", period).astype(float)
        second_quarter = person("il_ui_second_high_quarter_wages", period).astype(float)
        # Recover cents before handling an exact half-dollar average.
        high_two_wages = np.round(high_quarter + second_quarter, 2)
        return np.floor(high_two_wages / p.weeks_in_highest_quarters + 0.5)
