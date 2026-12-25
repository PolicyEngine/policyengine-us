from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.or.odhs.tanf.eligibility._financial_group import (
    excluded_from_financial_group,
)


class or_tanf_financial_group_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF financial group vehicle equity"
    documentation = (
        "Total available vehicle equity before the exclusion, for the month and "
        "the TANF financial group associated with this SPM unit. Sum the "
        "members' available ownership shares after secured vehicle debt. "
        "Exclude equity owned outside the financial group, including by "
        "SSI cash recipients. Household equity is an estimate only when the "
        "SPM unit covers the whole household and has no excluded caretaker "
        "or SSI cash recipient. "
        "Supply the group's amount, including zero, as a monthly SPM-unit input "
        "when the household is shared or the estimate does not apply."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0360.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=3",
        "https://ch461rules.odhs.oregon.gov/rules/461-140-0020.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        excluded = excluded_from_financial_group(spm_unit.members, period)
        use_household_equity = whole_household & ~spm_unit.any(excluded)
        household_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        return where(use_household_equity, household_equity, 0)
