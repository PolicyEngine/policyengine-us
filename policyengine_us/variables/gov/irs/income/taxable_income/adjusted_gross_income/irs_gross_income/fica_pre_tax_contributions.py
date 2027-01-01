from policyengine_us.model_api import *


class fica_pre_tax_contributions(Variable):
    value_type = float
    entity = Person
    label = "FICA pre-tax contributions"
    unit = USD
    documentation = (
        "Amounts in employment_income that are not FICA wages. Income tax "
        "wages leave them out too (pre_tax_contributions), except "
        "s_corp_shareholder_health_insurance_premiums, which stay in W-2 "
        "box 1."
    )
    definition_period = YEAR
    current_law_read = True
    adds = "gov.irs.gross_income.fica_pre_tax_contributions"
    reference = "IRC §3121(a)"
