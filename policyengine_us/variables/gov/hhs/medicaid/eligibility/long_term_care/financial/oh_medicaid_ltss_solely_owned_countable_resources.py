from policyengine_us.model_api import *


class oh_medicaid_ltss_solely_owned_countable_resources(Variable):
    value_type = float
    entity = Person
    label = "Ohio Medicaid LTSS applicant solely owned or titled countable resources"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional Ohio countable-resource balance solely owned by or titled "
        "to the institutionalized spouse for the Ohio Admin. Code "
        "5160:1-6-04(E)(6) spousal-refusal / support-assignment exception. "
        "Under 5160:1-6-04(E)(6), when the community spouse refuses to "
        "cooperate or make resources available and an assignment or hardship "
        "prong is met, eligibility turns on whether countable resources "
        "solely owned by or titled to the institutionalized spouse are at or "
        "below $2,000. When unspecified (-1), the screen falls back to "
        "medicaid_ltss_countable_resources."
    )
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3",
    )
