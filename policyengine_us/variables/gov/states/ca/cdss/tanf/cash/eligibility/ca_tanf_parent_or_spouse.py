from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_or_spouse,
)


class ca_tanf_parent_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Parent or spouse of a parent in the CalWORKs household"
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 36-37, 40-41
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=36"

    def formula(person, period, parameters):
        # Include parents on SSI even though they are outside the assistance unit.
        return parent_or_spouse(person, period, parameters)
