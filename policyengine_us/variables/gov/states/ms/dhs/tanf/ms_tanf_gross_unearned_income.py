from policyengine_us.model_api import *


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = "ms_tanf_is_assistance_unit_member"
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458"

    adds = ["tanf_gross_unearned_income"]
