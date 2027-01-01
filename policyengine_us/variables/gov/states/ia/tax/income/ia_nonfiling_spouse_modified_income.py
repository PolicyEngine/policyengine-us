from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    UNREPORTED_INCOME,
)


class ia_nonfiling_spouse_modified_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa modified income of a nonfiling spouse"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    # PDF pages 7, 12
    reference = "https://revenue.iowa.gov/media/4435/download?inline#page=7"
    documentation = (
        "Enter the spouse's net income from all sources, including Iowa's "
        "add-backs, when there is no linked separate return. Enter zero if "
        "the spouse had no income. The default of $1 billion means that the "
        "income was not reported. "
        "The amount counts for the low-income exemption, the tax reduction and "
        "the alternate tax. The alternate tax is refused when it is not "
        "reported. The model compares the couple's whole alternate tax with the "
        "filer's regular tax alone, so model a spouse who owes regular tax as a "
        "linked separate return."
    )
    default_value = UNREPORTED_INCOME
