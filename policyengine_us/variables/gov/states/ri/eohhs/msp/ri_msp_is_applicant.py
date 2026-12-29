from policyengine_us.model_api import *


class ri_msp_is_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.RI
    label = "Applying for the Rhode Island Medicare Premium Payment Program"
    documentation = (
        "Whether this person applies with their spouse for the monthly determination. "
        "A co-resident spouse eligible for Medicare is assumed to apply unless "
        "reported otherwise. This determines whose resources or income the other "
        "applicant counts. When overriding this input, report every person in "
        "the simulation for that month. Omitted people then default to false."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"

    def formula(person, period, parameters):
        return person("is_medicare_eligible", period.this_year)
