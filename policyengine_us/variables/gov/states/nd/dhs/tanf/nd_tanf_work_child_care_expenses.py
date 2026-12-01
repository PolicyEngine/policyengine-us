from policyengine_us.model_api import *


class nd_tanf_work_child_care_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Verified work-related child care costs claimed for North Dakota TANF"
    unit = USD
    definition_period = MONTH
    # Use the reported month only. Longer periods aggregate reported months.
    calculate_output = calculate_output_add
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=39",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm",
    )
    documentation = (
        "Enter the provider-verified cost in the month of care if the family claims "
        "the TANF deduction. Include necessary care for paid employment that an "
        "employed caretaker relative pays from their own funds for a "
        "child who lives in the household and receives assistance. Exclude costs "
        "paid by a nonlegally responsible ineligible caretaker, subject to "
        "reimbursement, or for care from providers excluded by section "
        "75-02-01.2-53. Report actual CCAP payment separately."
    )
