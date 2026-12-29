from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    modified_gross_income,
)


class nm_modified_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico modified gross income"
    unit = USD
    documentation = (
        "All income of the taxpayer, spouse and dependents, undiminished by "
        "losses and from whatever source, for the New Mexico rebates and "
        "credits on Schedule PIT-RC. Each listed source counts at zero or "
        "more: a person-level source is floored for each person before the "
        "tax unit sums it, so one person's loss does not reduce another "
        "person's income, and a source defined for the tax unit or a larger "
        "group is floored for the tax unit."
    )
    definition_period = YEAR
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503656",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-3.3.1.10",
        "https://taxsim.nber.org/historical_state_tax_forms/NM/2025/NM_PIT_RC_INST.PDF#page=4",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        # Per NM Admin Code 3.3.1.10(B):
        # "zero is the lowest amount which may be reported for any item
        # in computing 'modified gross income'"
        # "The loss from one business or activity shall not reduce
        # the income from another business or activity."
        # PIT-RC line 8: you "may not offset the loss of one business, farm,
        # or rental against the profit of another business, farm, or rental
        # or against any other source of income."
        return modified_gross_income(tax_unit, period, parameters)
