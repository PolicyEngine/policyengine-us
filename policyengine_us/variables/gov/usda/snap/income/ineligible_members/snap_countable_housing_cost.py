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
        "Rent, property taxes and other housing costs that count toward SNAP's "
        "shelter deduction, without utilities. What an ineligible member pays "
        "or is billed for counts at that member's share, and what the others "
        "pay counts in full. Rent and property taxes belong to the person they "
        "are entered for. If the payer of any housing or dependent care cost "
        "isn't known, each member is assumed to pay the same amount."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        housing_cost = add(spm_unit, period, ["housing_cost"])
        expense_share = spm_unit("snap_expense_counted_share", period)
        paid = add(person, period, ["rent", "real_estate_taxes"])
        uncounted_share = 1 - person("snap_income_counted_share", period)
        # The other housing costs are entered for the whole SPM unit.
        unit_cost = housing_cost - spm_unit.sum(paid)
        by_payer = (
            housing_cost
            - spm_unit.sum(paid * uncounted_share)
            - unit_cost * (1 - expense_share)
        )
        # The same entries can fit a family whose ineligible member pays the
        # unit's other costs and one whose eligible member does. Until someone
        # is named, both keep the even split for all of their costs.
        named = spm_unit.any(person("pays_shelter_and_care_costs", period.this_year))
        care = spm_unit("snap_dependent_care_deduction", period)
        all_known = (unit_cost < HALF_A_CENT) & (care == 0)
        uses_payers = (
            (named | all_known)
            # A total entered below the sum of its parts says nothing about them.
            & (unit_cost > -HALF_A_CENT)
            & spm_unit("snap_expense_payers_matter", period)
        )
        return where(uses_payers, by_payer, expense_share * housing_cost)
