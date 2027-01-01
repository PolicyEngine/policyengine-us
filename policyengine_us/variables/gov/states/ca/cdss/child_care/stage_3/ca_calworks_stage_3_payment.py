from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement.ca_calworks_child_care_payment import (
    regional_market_rate_payment,
)


class ca_calworks_stage_3_payment(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Stage 3 child care payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_stage_3_eligible"
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=10372.5.&lawCode=WIC"

    def formula(person, period, parameters):
        # Uses same RMR payment structure as Stage 1 and Stage 2
        return regional_market_rate_payment(person, period, parameters)
