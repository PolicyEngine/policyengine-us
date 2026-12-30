from policyengine_us.model_api import *


class medicare_part_d_state_contribution(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Phased-down state contribution to Medicare Part D"
    documentation = (
        "Amount the state pays into the Medicare Prescription Drug Account "
        "under 42 U.S.C. 1396u-5(c). The CMS rate already includes the "
        "state share and the phased-down factor. This transfer shifts cost "
        "from the federal government to the state without changing the "
        "person's benefits. The model uses CMS rates from January 2025 "
        "through September 2027 and holds the last published rates flat "
        "for later months."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396u-5#c",
        "https://www.cms.gov/files/document/statephaseddownbillingguide.pdf#page=3",
    )
    defined_for = "medicare_part_d_full_benefit_dual_eligible"

    def formula_2025(person, period, parameters):
        state = person.household("state_code", period.this_year)
        return parameters(period).gov.hhs.medicare.part_d.state_contribution[state]
