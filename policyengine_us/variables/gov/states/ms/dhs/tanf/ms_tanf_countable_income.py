from policyengine_us.model_api import *


class ms_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        # PDF pages 263, 458, 469, 474-476
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458",
    )
    # NOTE: Mississippi has 6-month and 3-month total earned income disregards
    # that cannot be tracked in PolicyEngine. This simplified implementation
    # does not apply those time-limited disregards.

    adds = [
        "ms_tanf_countable_earned_income",
        "ms_tanf_gross_unearned_income",
        "ms_tanf_stepparent_income",
    ]
