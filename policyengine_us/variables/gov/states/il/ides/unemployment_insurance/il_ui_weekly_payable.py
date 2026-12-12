from policyengine_us.model_api import *


class il_ui_weekly_payable(Variable):
    """Weekly benefit after the partial-earnings reduction and dependent allowance."""

    value_type = float
    entity = Person
    label = "Illinois UI weekly benefit payable"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_monetarily_eligible"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K239.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K402.html",
        "https://www.ilga.gov/agencies/JCAR/EntirePart?titlepart=05602920",
        "https://ides.illinois.gov/unemployment/resources/partial-benefits.html",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.partial
        wba = person("il_ui_weekly_benefit_amount", period)
        allowance = person("il_ui_dependent_allowance", period)
        earnings = person("il_ui_gross_weekly_earnings", period)
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        reduced_benefit = np.ceil(wba - reduction)
        return where(earnings < wba, reduced_benefit + allowance, 0)
