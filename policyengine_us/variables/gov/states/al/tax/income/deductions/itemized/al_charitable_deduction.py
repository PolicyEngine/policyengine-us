from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class al_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama charitable contribution deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AL
    documentation = (
        "Applies the section 170 limits, and from 2026 the 0.5% floor, "
        "to Alabama adjusted gross income."
    )
    reference = (
        "https://alison.legislature.state.al.us/code-of-alabama?section=40-18-15",
        "https://admincode.legislature.state.al.us/api/chapter/810-3-15",  # Rule 810-3-15-.17
    )

    def formula(tax_unit, period, parameters):
        # Rule 810-3-15-.17 makes Alabama AGI the contribution base, and the
        # 2025 Form 40 instructions apply it to every limitation.
        contribution_base = max_(tax_unit("al_agi", period), 0)
        return charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, contribution_base
        )
