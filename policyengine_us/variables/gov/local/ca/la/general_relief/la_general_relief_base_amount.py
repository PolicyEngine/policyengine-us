from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.net_income.la_general_relief_net_income_limit import (
    has_earnings,
)


class la_general_relief_base_amount(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Los Angeles County General Relief base amount"
    definition_period = MONTH
    defined_for = "la_general_relief_eligible"
    reference = (
        "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/issuance/aid-payments.html",
        "https://file.lacounty.gov/SDSInter/dpss/1147880_intake-packet-gr-english.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.la.general_relief
        spouse_case = spm_unit("la_general_relief_spouse_case", period)
        base_amount = where(spouse_case, p.amount.married, p.amount.single)
        # The base amount phases out for recipients
        net_income = spm_unit("la_general_relief_net_income", period)
        excess_net_income = max_(net_income - p.phase_out.start, 0)
        phase_out_end = where(spouse_case, p.phase_out.max_married, p.phase_out.max)
        phase_out_width = phase_out_end - p.phase_out.start
        reduction_percent = min_(excess_net_income / phase_out_width, 1)
        recipient = spm_unit("la_general_relief_recipient", period)
        # LA only reduces the amount for recipients, not new registrants.
        # County Code 2.102.100(A) and (I) count unearned income in full.
        reduction = recipient * where(
            spouse_case & ~has_earnings(spm_unit, period),
            net_income,
            base_amount * reduction_percent,
        )
        return max_(base_amount - reduction, 0)
