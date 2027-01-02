from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_files_separately import (
    files_separately,
)
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    personal_credits_by_table,
)
from policyengine_us.variables.gov.states.ar.tax.income.ar_uses_low_income_tax_tables import (
    low_income_table_sets_joint_tax,
)


class ar_personal_credits_base(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas base personal credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf#page=1",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        # PDF pages 12, 14
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        regular, extra = personal_credits_by_table(tax_unit, period, parameters)
        # The joint table election does not apply if the spouses file separately.
        uses_low = low_income_table_sets_joint_tax(tax_unit, period, parameters)
        separate = files_separately(tax_unit, period, parameters)
        return regular + extra * (uses_low & ~separate)
