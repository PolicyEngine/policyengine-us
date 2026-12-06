from policyengine_us.model_api import *


class ca_medicaid_ltss_home_assessed_value(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    label = "California Medi-Cal LTSS home tax-assessed value"
    documentation = (
        "Latest county tax-assessed value of the applicant's principal "
        "residence (Cal. Welf. & Inst. Code § 14006.15(a)). When >= 0, "
        "California home equity uses min(assessed value, market appraisal) net "
        "of encumbrances."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB116",
    )

    def formula(person, period, parameters):
        return person.empty_array() - 1.0
