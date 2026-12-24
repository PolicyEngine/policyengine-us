from policyengine_us.model_api import *


class id_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Idaho UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "id_ui_monetarily_eligible"
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1312/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.partial
        wba = person("id_ui_weekly_benefit_amount", period)
        earnings = person("id_ui_gross_weekly_earnings", period)
        reduction = max_(earnings - wba * p.disregard_rate, 0)
        return where(
            earnings < wba * p.eligibility_ceiling_rate,
            max_(np.floor(wba - reduction), 0),
            0,
        )
