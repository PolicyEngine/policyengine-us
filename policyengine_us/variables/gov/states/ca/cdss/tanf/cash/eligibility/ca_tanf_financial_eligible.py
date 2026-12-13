from policyengine_us.model_api import *


class ca_tanf_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Financial Eligibility"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # AB 74 (2013), WIC 11322.63(b) and 11322.64(f).
        "https://www.leginfo.ca.gov/pub/13-14/bill/asm/ab_0051-0100/ab_74_bill_20130627_chaptered.html",
        # PDF pages 11, 13, 16. MPP 44-207.11, .111, .211 and statutory references.
        "https://cdss.ca.gov/ord/entres/getinfo/pdf/11EAS.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        tanf_enrolled = spm_unit("is_tanf_enrolled", period.first_month)
        # A qualifying reapplication in any month can use the recipient test
        # in the annual budget under EAS 44-207.111.
        qualifying_returner = False
        for month in period.get_subperiods(MONTH):
            months_since_employment_ended = spm_unit(
                "ca_tanf_months_since_qualifying_subsidized_employment_ended", month
            )
            qualifying_returner = qualifying_returner | (
                (months_since_employment_ended >= 0)
                & (months_since_employment_ended <= 3)
            )
        applicant_test = spm_unit("ca_tanf_applicant_financial_test", period)
        recipient_test = spm_unit("ca_tanf_recipient_financial_test", period)

        return where(
            tanf_enrolled | qualifying_returner,
            recipient_test,
            applicant_test & recipient_test,
        )
