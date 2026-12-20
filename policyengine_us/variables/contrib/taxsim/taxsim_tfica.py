from policyengine_us.model_api import *


class taxsim_tfica(Variable):
    value_type = float
    entity = TaxUnit
    label = "Employee share of FICA + SECA + Additional Medicare Tax"
    unit = USD
    definition_period = YEAR
    reference = "https://taxsim.nber.org/taxsim35/"

    adds = [
        "employee_social_security_tax",
        "employee_medicare_tax",
        "additional_medicare_tax",
        "self_employment_tax",
    ]
