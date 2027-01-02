from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_limit,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    round_snap_amount,
    snap_rounding,
)


def excess_medical_expense_deduction(spm_unit, period, parameters, rounding):
    """The larger of medical costs over the disregard and the state standard."""
    # 7 CFR 273.9(d)(3) allows the deduction only for elderly or
    # disabled household members (as defined in 271.2); nonhousehold
    # members and prorated ineligible members are not household
    # members, so their expenses do not count.
    person = spm_unit.members
    threshold = parameters(period).gov.usda.elderly_age_threshold
    elderly = where(
        reported(person, "is_usda_elderly", period.this_year),
        person("is_usda_elderly", period.this_year),
        each_age_in_month(person, period) >= threshold,
    )
    disabled = person("is_usda_disabled", period.this_year)
    nonmember = person("is_snap_nonhousehold_member", period)
    prorated = person("is_snap_prorated_income_member", period)
    moop = person("snap_allowable_medical_expenses", period) * ~(nonmember | prorated)
    elderly_disabled_moop = spm_unit.sum(moop * (elderly | disabled))
    p = parameters(period).gov.usda.snap.income.deductions.excess_medical_expense
    # The states that round keep the cents of each cost and round the total, most
    # of them before testing it: $35.39 is $35, which isn't over the disregard.
    costs = round_snap_amount(elderly_disabled_moop, rounding.medical_costs)
    tested_costs = round_snap_amount(elderly_disabled_moop, rounding.medical_test)
    excess = max_(costs - p.disregard, 0)
    # Calculate standard medical deduction (SMD).
    state = spm_unit.household("state_code_str", period)
    standard = p.standard[state]
    standard_claimable = where(
        exceeds_snap_limit(tested_costs, p.disregard), standard, 0
    )
    # Return the greater of SMD and normal deduction.
    return max_(excess, standard_claimable)


class snap_excess_medical_expense_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP excess medical expense deduction"
    unit = USD
    documentation = "Deduction from SNAP gross income for excess medical expenses"
    definition_period = MONTH
    reference = [
        "https://www.law.cornell.edu/uscode/text/7/2014#e_5",
        "https://www.law.cornell.edu/cfr/text/7/273.9#d_3",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    ]

    def formula(spm_unit, period, parameters):
        rounding = snap_rounding(spm_unit, period, parameters)
        return excess_medical_expense_deduction(spm_unit, period, parameters, rounding)
