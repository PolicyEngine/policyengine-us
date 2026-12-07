from policyengine_us.model_api import *


class me_medicaid_ltss_deductible_budget_start_offset(Variable):
    value_type = int
    entity = Person
    label = "Maine Medicaid LTSS 6-month deductible period start offset (months before evaluated month)"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional month-scoped integer offset (0 to 5) identifying how many "
        "months before the evaluated month the applicant's fixed 6-month "
        "MaineCare medically needy deductible period began under Approved SPA "
        "ME-20-0005 pp. 19-21 and 10-144 C.M.R. ch. 332 Part 7. When -1 "
        "(default), the model anchors fixed 6-month budget blocks from the "
        "start of the applicant's continuous institutional spell (offset = "
        "months_since_spell_start % 6). Under Approved SPA ME-20-0005 p. 21 "
        "§ C.2.c and 42 C.F.R. § 435.831(f)(6), previously used expenses are "
        "not double-counted, while unused unpaid medical expenses from the "
        "prior 6-month budget block (or the remaining unpaid excess above "
        "the prior block's deductible) carry over to the next budget period. "
        "Set 0 to explicitly begin a new 6-month budget period in the "
        "evaluated month. Resets to -1 in unspecified months."
    )
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-20-0005.pdf#page=19",
    )

    def formula(person, period, parameters):
        return -1
