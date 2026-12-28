from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums


class ca_tanf_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Exempt Eligibility"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf"

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
        # SSI spreads a railroad lump sum over the year, so test receipt without it,
        # as ca_tanf_is_assistance_unit_member does.
        without_awards = without_railroad_lump_sums(spm_unit, period)
        qualifies = add(without_awards.members, period, sources) > 0
        # MPP 89-110.21-.22, Examples 1 and 5. Each parent must qualify.
        # Keep the unit test for receipt if no parent can be identified.
        parent = spm_unit.members("ca_tanf_parent_or_spouse", period)
        return where(
            spm_unit.any(parent),
            ~spm_unit.any(parent & ~qualifies),
            add(without_awards, period, sources) > 0,
        )
