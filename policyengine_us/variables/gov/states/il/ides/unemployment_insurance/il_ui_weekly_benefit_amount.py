from policyengine_us.model_api import *


class il_ui_weekly_benefit_amount(Variable):
    documentation = """
    Weekly benefit for total unemployment, excluding dependents' allowances,
    for a claimant who meets the base-period test. It stays positive for one
    who fails only the 820 ILCS 405/607(B) requalifying test, which multiplies
    it; il_ui is then zero.
    """

    value_type = float
    entity = Person
    label = "Illinois UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_meets_base_period_test"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=19",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.wba
        prior_wage = person("il_ui_prior_average_weekly_wage", period).astype(float)
        # Remove floating-point noise before rounding up to the next dollar.
        benefit = np.ceil(np.round(prior_wage * p.rate, 3))
        maximum = np.ceil(np.round(p.statewide_average_weekly_wage * p.rate, 5))
        return clip(benefit, p.min_amount, maximum)
