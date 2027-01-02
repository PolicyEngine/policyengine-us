import numpy as np

from policyengine_us.model_api import *

# Each state program whose rules bar providers from collecting charges above
# its rate, and the variable holding those charges.
WRITE_OFFS = {
    "co_child_care_subsidies": "co_ccap_charges_above_rate",
    "dc_child_care_subsidies": "dc_ccsp_charges_above_rate",
    "oh_child_care_subsidies": "oh_ccap_charges_above_rate",
}


def subsidy_in_effect(population, name, period, parameters):
    """Whether a subsidy variable still pays: neither a reform's
    neutralize_variable nor its gov.abolitions switch has turned it off.

    A provider absorbs charges under a subsidy program's rules only while the
    program pays, so a reform that repeals the subsidy removes the charges the
    provider would have absorbed along with it. Repeal can come through either
    route, and both leave the subsidy variable at zero.

    Core reads a variable's switch at the start of the period it calculates,
    so an annual subsidy follows January's switch all year, and this does the
    same. A reform that clears a switch leaves the subsidy paying, as in Core.
    """
    variable = population.simulation.tax_benefit_system.get_variable(name)
    if variable is None or variable.is_neutralized:
        return False
    if variable.definition_period == YEAR:
        period = period.this_year
    return not getattr(parameters(period).gov.abolitions, name, False)


def counted_programs(spm_unit, period, parameters):
    """The state programs child_care_subsidies adds up, none once it is off."""
    if not subsidy_in_effect(spm_unit, "child_care_subsidies", period, parameters):
        return []
    return parameters(period).gov.hhs.ccdf.child_care_subsidy_programs


def listed_amounts(spm_unit, period, parameters, amounts):
    """The year's total of `amounts`, a variable for each subsidy program, over
    the programs child_care_subsidies counts."""
    # child_care_subsidies credits only the listed programs, so a program
    # left off the list leaves its payment, its write-off and the rest out.
    programs = counted_programs(spm_unit, period, parameters)
    listed = [program for program in amounts if program in programs]
    if not listed:
        return spm_unit.filled_array(0)
    subsidies = spm_unit("child_care_subsidies", period)
    total = spm_unit.filled_array(0.0)
    for program in listed:
        payment = add(spm_unit, period, [program])
        # A zero total when the program would pay means the family is outside
        # the program. No fiscal agreement bars the provider's charges
        # (8 CCR 1403-1 3.128(T)). Without an entry, the total sums the
        # programs, so this cannot happen under the default formula.
        # Ignore float residue when the fee exactly covers the county rate.
        outside = (subsidies == 0) & (np.round(payment, 2) > 0)
        total += where(outside, 0, add(spm_unit, period, [amounts[program]]))
    return total


class child_care_charges_providers_absorb(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care charges providers absorb under subsidy rules"
    documentation = (
        "Charges above a child care subsidy program's rate that the program's "
        "rules bar the provider from collecting from the family. They count "
        "for the programs child_care_subsidies counts, those in "
        "gov.hhs.ccdf.child_care_subsidy_programs. A reform that repeals "
        "child_care_subsidies, or a state program's own subsidy, removes "
        "these charges with it. Entering zero for child_care_subsidies "
        "ends the write-off if the program would pay the family. Entering "
        "zero for co_child_care_subsidies keeps the write-off when the "
        "parent fee uses up Colorado's payment."
    )
    unit = USD
    current_law_read = True

    def formula(spm_unit, period, parameters):
        return listed_amounts(spm_unit, period, parameters, WRITE_OFFS)
