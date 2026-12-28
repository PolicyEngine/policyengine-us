from policyengine_us.model_api import *


class in_ssp_rcap_pays_excess(Variable):
    value_type = bool
    entity = Person
    label = (
        "Indiana RCAP recipient elects to pay the full income excess to the facility"
    )
    definition_period = MONTH
    defined_for = StateCode.IN
    documentation = (
        "Enter this and in_ssp_rcap_continuing as true for a resident who was already "
        "receiving the assistance when the income rose above the ceiling and "
        "who pays the excess to the home (455 IAC 1-4-4). Without both "
        "entries, a resident above the ceiling is taken for an applicant."
    )
    reference = (
        "https://openindianalaw.org/code/12-10-6-4",
        "https://www.law.cornell.edu/regulations/indiana/455-IAC-1-4-4",
    )
