from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income_person import (
    applying_parents,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.eligibility.ma_ccfa_family_size import (
    family_size,
)
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class ma_ccfa_family_size_in_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Family size for Massachusetts Child Care Financial Assistance this month"
    documentation = (
        "Count applying parents and their dependents. A reported yearly size holds "
        "while the parents are those of January."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        parent = applying_parents(person, period)
        size = family_size(spm_unit, year, parent)
        entered, explicit = reported_amount(spm_unit, "ma_ccfa_family_size", year)
        if np.any(explicit):
            january = applying_parents(person, year.first_month)
            same = ~spm_unit.any(parent != january)
            size = where(explicit & same, entered, size)
        return size
