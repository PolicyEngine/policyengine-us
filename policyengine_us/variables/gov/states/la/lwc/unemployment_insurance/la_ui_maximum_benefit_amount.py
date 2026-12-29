from policyengine_us.model_api import *


class la_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83608"

    def formula(person, period, parameters):
        wba = person("la_ui_weekly_benefit_amount", period)
        max_weeks = person("la_ui_max_weeks", period)
        return np.floor(wba * max_weeks + 0.5)
