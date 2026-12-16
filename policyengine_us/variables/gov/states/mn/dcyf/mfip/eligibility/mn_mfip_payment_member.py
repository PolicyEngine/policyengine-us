from policyengine_us.model_api import *


class mn_mfip_payment_member(Variable):
    value_type = bool
    entity = Person
    label = "Member eligible for payment in the Minnesota MFIP assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.eligibility
        year = period.this_year
        status = person("immigration_status", year).decode_to_str()
        immigration = person("is_citizen_or_legal_immigrant", year) | np.isin(
            status, p.state_funded_immigration_statuses
        )
        excluded = (person("ssi", period) > 0) | (person("mn_msa_person", period) > 0)
        return person("mn_mfip_family_member", period) & immigration & ~excluded
