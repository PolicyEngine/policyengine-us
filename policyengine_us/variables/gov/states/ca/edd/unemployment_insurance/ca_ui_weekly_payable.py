from policyengine_us.model_api import *


class ca_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "California UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_ui_monetarily_eligible"
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1252.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1279.",
        "https://edd.ca.gov/en/UIBDG/Total_and_Partial_Unemployment_TPU_5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.partial
        wba = person("ca_ui_weekly_benefit_amount", period)
        earnings = person("ca_ui_gross_weekly_earnings", period)
        disregard = max_(p.disregard_amount, p.disregard_rate * earnings)
        countable_earnings = max_(earnings - disregard, 0)
        # CUIC § 1252(a)(2): test earnings after the disregard against WBA.
        # CUIC § 1279(b): round a positive benefit up to the next dollar.
        return np.ceil(max_(wba - countable_earnings, 0))
