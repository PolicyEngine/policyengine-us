from policyengine_us.model_api import *


def has_earnings(spm_unit, period):
    # Job income in the GR income sources. A loss cannot offset another
    # person's positive earnings for this test.
    person = spm_unit.members
    return spm_unit.any(
        (person("irs_employment_income", period) > 0)
        | (person("self_employment_income", period) > 0)
        | (person("sstb_self_employment_income", period) > 0)
    )


class la_general_relief_net_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Limit for the Los Angeles County General Relief net income requirements"
    definition_period = MONTH
    # Person has to be a resident of LA County
    defined_for = "in_la"
    # PDF pages 4, 7
    reference = "https://file.lacounty.gov/SDSInter/dpss/1147880_intake-packet-gr-english.pdf#page=4"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.la.general_relief.eligibility.limit.income
        spouse_case = spm_unit("la_general_relief_spouse_case", period)
        applicant_limit = where(spouse_case, p.applicant.married, p.applicant.single)
        recipient = spm_unit("la_general_relief_recipient", period)
        # County Code 2.102.100(I) exempts earnings only.
        married_limit = where(
            has_earnings(spm_unit, period), p.recipient_married, p.applicant.married
        )
        recipient_limit = where(spouse_case, married_limit, p.recipient)
        return where(recipient, recipient_limit, applicant_limit)
