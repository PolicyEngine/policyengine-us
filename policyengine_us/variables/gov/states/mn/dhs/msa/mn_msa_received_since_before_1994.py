from policyengine_us.model_api import *


class mn_msa_received_since_before_1994(Variable):
    value_type = bool
    entity = Person
    label = "Continuous Minnesota Supplemental Aid eligibility since before 1994"
    documentation = (
        "The person received Minnesota Supplemental Aid before January 1, 1994 "
        "and eligibility has never ended for a full calendar month since."
    )
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.3"
