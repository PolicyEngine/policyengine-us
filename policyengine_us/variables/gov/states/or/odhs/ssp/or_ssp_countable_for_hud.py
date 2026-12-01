from policyengine_us.model_api import *


class or_ssp_countable_for_hud(Variable):
    value_type = float
    entity = Person
    label = "Oregon SSP countable for HUD"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.OR
    reference = (
        # 24 CFR 5.609(b)(19) and (24), 88 FR 9658.
        "https://www.govinfo.gov/content/pkg/FR-2023-02-14/pdf/2023-01617.pdf#page=59",
        # Former 24 CFR 5.609(c)(9).
        "https://www.govinfo.gov/content/pkg/CFR-2017-title24-vol1/pdf/CFR-2017-title24-vol1-sec5-609.pdf#page=3",
        # OAR 461-155-0630(2)(a).
        "https://ch461rules.odhs.oregon.gov/rules/461-155-0630.pdf#page=1",
        # OAR 461-155-0630(2)(a), historical versions, PDF pages 1 and 9.
        "https://ch461rules.odhs.oregon.gov/historical/461-155-0630_history.pdf#page=1",
        # DHS 2818 (10/2026)
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=583",
    )
    documentation = (
        "Oregon SSP for HUD income, excluding the in-home reimbursement "
        "and the nonrecurring initial room and board payment."
    )

    def formula(person, period, parameters):
        category = person("or_ssp_category", period)
        c = category.possible_values
        excluded = (category == c.IN_HOME) | (category == c.INITIAL_ROOM_BOARD)
        return where(excluded, 0, person("or_ssp", period))
