from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement.ca_calworks_child_care_payment import (
    regional_market_rate_payment,
)


class ca_capp_payment(Variable):
    value_type = float
    entity = Person
    label = "California Alternative Payment Program payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_capp_eligible"
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=10271.&lawCode=WIC"

    def formula(person, period, parameters):
        # CAPP uses same RMR payment structure as CalWORKs child care
        return regional_market_rate_payment(person, period, parameters)
