from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums


class ca_tanf_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Exempt Eligibility"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/12EAS.pdf#page=45"

    # Known simplification: exempt status regulation may require ALL adult
    # caretakers in the AU to qualify, not just any member. The current
    # sum treats any qualifying member as sufficient.
    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
        # SSI spreads a railroad lump sum over the year, so test receipt without it,
        # as ca_tanf_is_assistance_unit_member does.
        without_awards = without_railroad_lump_sums(spm_unit, period)
        return add(without_awards, period, sources) > 0
