from policyengine_us.model_api import *


MAY_2024 = period("2024-05")


class acp_may_2024_discount(Variable):
    value_type = float
    entity = SPMUnit
    label = "ACP discount passed through in May 2024"
    documentation = (
        "Dollar discount passed through in May 2024. Enter zero if no discount "
        "was passed through. The default is the applicable reimbursement ceiling "
        "for annual periods containing May 2024 and zero otherwise."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.ecfr.gov/on/2024-05-01/title-47/chapter-I/subchapter-B/part-54/subpart-R/section-54.1803#p-54.1803(a)",
        "https://docs.fcc.gov/public/attachments/DA-24-342A1.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        if MAY_2024 not in period.get_subperiods(MONTH):
            return 0

        amount = parameters(MAY_2024.stop).gov.fcc.acp.amount
        tribal = spm_unit.household("is_on_tribal_land", period)
        return where(tribal, amount.tribal, amount.standard)
