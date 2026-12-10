from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit


class ms_liheap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Mississippi LIHEAP annual income limit"
    defined_for = StateCode.MS
    reference = (
        # Rule 6.1 C (page 22) and the Appendix 60% State Median Income table
        # (page 58).
        "https://www.sos.ms.gov/adminsearch/ACCode/00000693c.pdf#page=58",
        # FY2027 plan item 2.1 and Eligibility and Benefit Determination
        # attachment. PDF pages 8, 54
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/FY-2027-LIHEAP-State-Plan-Final-Unmarked.pdf#page=8",
        # HHS Attachment 4, 60% SMI for mandatory use in FY2027, Mississippi.
        # PDF pages 2, 5
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_Att4SMITable_States_FY2027.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.mdhs.liheap
        size = spm_unit("ms_liheap_household_size", period)
        state = spm_unit.household("state_code_str", period)
        # The HHS floor order reproduces all 20 published FY2026 rows and the
        # FY2027 HHS Attachment 4 amounts for sizes 1 to 12 (28,087 for one
        # person). The FY2027 benefit matrix prints its last-band tops $1 higher
        # at sizes 1, 6, 8, 10, 13, 15, 17 and 19 (28,088 for one person). The
        # limit stays at the HHS amounts: the plan sets eligibility "at or below
        # 60% of the State Median Income guidelines that are in effect", and
        # 28,088 is above the exact 28,087.80.
        limit = liheap_smi_limit(size, state, p.income_limit, period, parameters)
        return where(size > 0, limit, 0)
