from policyengine_us.model_api import *


class ky_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Kentucky UI maximum weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=54211"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.duration
        return p.maximum_weeks
