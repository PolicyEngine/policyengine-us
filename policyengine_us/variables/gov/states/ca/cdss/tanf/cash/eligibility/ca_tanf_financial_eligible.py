from policyengine_us.model_api import *


class ca_tanf_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Financial Eligibility"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # AB 74 (2013), section 38(a), amending WIC 11450.12(a).
        "https://www.leginfo.ca.gov/pub/13-14/bill/asm/ab_0051-0100/ab_74_bill_20130627_chaptered.html",
        # PDF pages 11, 13, 16. MPP 44-207.11, .111, .211 and statutory references.
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/11EAS.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        # MPP 44-207.11 applies the applicant test to applicants only.
        current_recipient = spm_unit("ca_tanf_considered_current_recipient", period)
        applicant_test = spm_unit("ca_tanf_applicant_financial_test", period)
        recipient_test = spm_unit("ca_tanf_recipient_financial_test", period)

        return where(
            current_recipient,
            recipient_test,
            applicant_test & recipient_test,
        )
