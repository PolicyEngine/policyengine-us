from policyengine_us.model_api import *


class nd_tanf_work_child_care_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Work-related child care costs claimed for North Dakota TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=39",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm",
    )
    documentation = (
        "Verified cost, in the month of care, that an employed caretaker relative "
        "pays from their own funds for a child in the household who receives "
        "assistance. Leave out costs that are reimbursed. The deduction applies "
        "only when the family gets no Child Care Assistance Program payment "
        "(nd_ccap) for the month. A family that chooses the TANF deduction "
        "instead enters 0 in nd_ccap. That entry sets nd_ccap to 0 for every family "
        "in the run without an entry, so enter it for each of them. Before April "
        "2026 the state capped the deduction at the CCAP rate, and the model "
        "deducts nothing."
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return spm_unit.filled_array(0)
