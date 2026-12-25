from policyengine_us.model_api import *


class ca_tanf_considered_current_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Considered a current recipient for California CalWORKs financial eligibility"
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    documentation = (
        "Whether the family is enrolled in CalWORKs in January, or reapplies in "
        "any month of the year within three calendar months of qualifying "
        "subsidized employment ending. Both financial tests use it."
    )
    reference = (
        # AB 74 (2013), WIC 11322.63(b) and 11322.64(f).
        "https://www.leginfo.ca.gov/pub/13-14/bill/asm/ab_0051-0100/ab_74_bill_20130627_chaptered.html",
        # PDF pages 11, 16. MPP 44-207.111 and statutory references.
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/11EAS.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period.first_month)
        # MPP 44-207.111: an individual who applies after leaving aid due to
        # qualifying subsidized employment income "shall be considered a current
        # recipient for the purpose of determining CalWORKs financial
        # eligibility." The annual budget counts a reapplication in any month.
        qualifying_returner = False
        for month in period.get_subperiods(MONTH):
            months_since_employment_ended = spm_unit(
                "ca_tanf_months_since_qualifying_subsidized_employment_ended", month
            )
            qualifying_returner = qualifying_returner | (
                (months_since_employment_ended >= 0)
                & (months_since_employment_ended <= 3)
            )
        return enrolled | qualifying_returner
