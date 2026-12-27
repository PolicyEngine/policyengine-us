from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    HALF_A_CENT,
)


class snap_countable_housing_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable housing cost"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Housing costs excluding utilities. Without a marked payer, split all "
        "costs evenly because rent and tax entries do not identify who was "
        "billed. Otherwise prorate only marked members' own rent and taxes "
        "and their shares of common costs, subject to state rules."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        housing_cost = add(spm_unit, period, ["housing_cost"])
        expense_share = spm_unit("snap_expense_counted_share", period)
        year = period.this_year
        payer = person("pays_shelter_and_care_costs", year)
        paid = person("rent", year).astype(float) + person(
            "real_estate_taxes", year
        ).astype(float)
        uncounted_share = 1 - person("snap_income_counted_share", period)
        unit_cost = spm_unit("housing_cost", year).astype(float) - spm_unit.sum(paid)
        by_payer = (
            housing_cost
            - (
                spm_unit.sum(paid * payer * uncounted_share)
                + unit_cost * (1 - expense_share)
            )
            / MONTHS_IN_YEAR
        )
        # No amount, including a rounded care deduction, identifies a payer.
        # An inconsistent annual total cannot establish the allocation either.
        uses_payers = (
            spm_unit.any(payer)
            & (unit_cost > -HALF_A_CENT)
            & spm_unit("snap_expense_payers_matter", period)
        )
        return where(uses_payers, by_payer, expense_share * housing_cost)
