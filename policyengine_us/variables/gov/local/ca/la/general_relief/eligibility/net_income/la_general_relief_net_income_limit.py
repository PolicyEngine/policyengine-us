from policyengine_us.model_api import *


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
        married = add(spm_unit, period, ["is_married"])
        applicant_limit = where(
            married,
            p.applicant.married,
            p.applicant.single,
        )
        recipient = spm_unit("la_general_relief_recipient", period)
        # ABP 392 distinguishes one- and two-person recipient income limits.
        recipient_limit = where(married, p.recipient_married, p.recipient)
        return where(recipient, recipient_limit, applicant_limit)
