from policyengine_us.model_api import *


class wi_medicaid_ltss_deductible_budget_start_offset(Variable):
    value_type = int
    entity = Person
    label = "Wisconsin Medicaid LTSS 6-month deductible period start offset (months before evaluated month)"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped integer offset (0 to 5) identifying how many months "
        "before the evaluated month the applicant's elected Wisconsin "
        "six-month SSI-related Medicaid deductible period began under WI MEH "
        "§ 24.3 and Approved State Plan SPA WI-19-0011 pp. 29-30. For "
        "example, when evaluating July (2026-07) inside an elected "
        "April-September deductible period, set offset = 3 so the six-month "
        "budget sums positive monthly excesses and qualifying medical/care "
        "expenses across April through September. Defaults to 0 (six-month "
        "period beginning in the evaluated month). A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/24/24.3.htm",
        "https://www.dhs.wisconsin.gov/mandatoryreports/mastateplan/macproforms.pdf#page=29",
    )

    def formula(person, period, parameters):
        return 0
