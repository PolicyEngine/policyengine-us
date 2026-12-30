from policyengine_us.model_api import *


class mo_business_income_deduction(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Missouri business income deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2018.pdf#page=42",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2019.pdf#page=16",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2022.pdf#page=16",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2023.pdf#page=16",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.022",
    )
    defined_for = StateCode.MO

    def formula_2018(tax_unit, period, parameters):
        # Each spouse already subtracts their own Form MO-A amount in AGI.
        return tax_unit.sum(
            tax_unit.members("mo_business_income_deduction_person", period)
        )
