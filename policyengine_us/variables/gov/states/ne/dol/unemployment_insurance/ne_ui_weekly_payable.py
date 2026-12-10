from policyengine_us.model_api import *


class ne_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Nebraska UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ne_ui_monetarily_eligible"
    reference = ("https://nebraskalegislature.gov/laws/statutes.php?statute=48-625",)

    def formula(person, period, parameters):
        share = parameters(
            period
        ).gov.states.ne.dol.unemployment_insurance.partial.disregard_share
        wba = person("ne_ui_weekly_benefit_amount", period)
        earnings = max_(person("ne_ui_gross_weekly_earnings", period), 0)
        reduction = max_(earnings - share * wba, 0)
        return np.floor(max_(wba - reduction, 0))
