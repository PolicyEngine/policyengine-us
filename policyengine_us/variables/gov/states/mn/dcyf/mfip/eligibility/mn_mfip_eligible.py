from policyengine_us.model_api import *


class mn_mfip_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota MFIP"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.12",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.13",
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.2",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.eligibility
        person = spm_unit.members
        demographic = spm_unit("is_demographic_tanf_eligible", period)
        payment_member = spm_unit.any(person("mn_mfip_payment_member", period))
        legacy_immigration = spm_unit.any(
            person("is_citizen_or_legal_immigrant", period.this_year)
        )
        family_eligible = where(
            p.requires_caregiver, payment_member, legacy_immigration
        )

        income = spm_unit("mn_mfip_income_eligible", period)
        resources = spm_unit("mn_mfip_resources_eligible", period)
        combined_payment = spm_unit("mn_mfip_combined_payment", period)
        meets_minimum = combined_payment >= p.minimum_combined_payment
        return demographic & family_eligible & income & resources & meets_minimum
