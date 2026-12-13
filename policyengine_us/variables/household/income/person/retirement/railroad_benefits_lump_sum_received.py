from policyengine_us.model_api import *


class railroad_benefits_lump_sum_received(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad Retirement lump sum received this month"
    documentation = (
        "Report the month and amount of a one-time railroad payment for Colorado "
        "CCAP, Wisconsin Shares, and Wyoming child care. Include these dollars "
        "in the corresponding annual railroad lump sum and annual gross benefits. "
        "Colorado and Wisconsin average any undated portion over the year. "
        "Wyoming uses the reported dates to determine months of ineligibility."
    )
    calculate_output = calculate_output_add
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12754&fileName=8%20CCR%201403-1#page=44",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=63",
    )
