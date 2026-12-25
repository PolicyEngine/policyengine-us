from policyengine_us.model_api import *


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458"

    def formula(person, period, parameters):
        share = person("ms_tanf_income_share", period)
        return person("tanf_gross_unearned_income", period) * share
