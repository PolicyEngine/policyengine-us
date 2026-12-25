from policyengine_us.model_api import *


class ca_wdp_disability_eligible(Variable):
    value_type = bool
    entity = Person
    label = "California 250 Percent Working Disabled Program disability eligible"
    definition_period = YEAR
    reference = (
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://www.law.cornell.edu/regulations/california/22-CCR-50223",
        "https://stgenssa.sccgov.org/debs/program_handbooks/medi-cal/assets/26250WDP/ElgCriteria.htm",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        # Medi-Cal uses the federal Title II or Title XVI definition (22 CCR
        # 50223(a)(1)). This program disregards substantial gainful activity,
        # so read the SSI criteria before that screen, not is_ssi_disabled.
        meets_ssi_disability_criteria = person("meets_ssi_disability_criteria", period)
        is_disabled = person("is_disabled", period)
        is_blind = person("is_blind", period)
        receives_ssdi = person("social_security_disability", period) > 0
        return meets_ssi_disability_criteria | is_disabled | is_blind | receives_ssdi
