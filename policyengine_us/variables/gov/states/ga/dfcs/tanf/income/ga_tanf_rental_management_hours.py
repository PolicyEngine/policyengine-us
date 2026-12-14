from policyengine_us.model_api import *


class ga_tanf_rental_management_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Average weekly hours of active rental management for Georgia TANF"
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=273"
    defined_for = StateCode.GA
