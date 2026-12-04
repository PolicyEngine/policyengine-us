from policyengine_us.model_api import *


class railroad_benefits_lump_sum_received(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad Retirement lump sum received this month"
    documentation = (
        "Report the month and amount of a one-time railroad payment for Colorado "
        "CCAP and Wisconsin Shares. The same dollars belong in the appropriate "
        "annual railroad lump-sum input and in annual gross railroad benefits. "
        "Any part of the annual lump sum without a reported month is averaged "
        "over the year."
    )
    calculate_output = calculate_output_add
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=44",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=63",
    )
