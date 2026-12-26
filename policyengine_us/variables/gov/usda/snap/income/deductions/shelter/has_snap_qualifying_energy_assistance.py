from policyengine_us.model_api import *


class has_snap_qualifying_energy_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has energy assistance that counts for the SNAP heating allowance"
    documentation = (
        "Whether energy assistance (LIHEAP) above the yearly threshold gives the "
        "household the SNAP standard utility allowance in this month. Kentucky starts "
        "the allowance in the month after the approval and keeps it through the "
        "certification period. An entry for a month decides that month. For a first "
        "approval in December, enter false from January to December and true from the "
        "next January. For an approval in the year before, enter true for the months "
        "in which it still counts, or enter that year's amount of assistance. Without "
        "an entry, assistance above the threshold counts in every month of its "
        "calendar year, and an amount entered for the year before counts in every "
        "month too. Only the states in standard_with_energy_assistance read this, and "
        "where the law asks for an elderly or disabled member, an entry doesn't "
        "replace that condition."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        # MS 5500(B).
        "https://web.archive.org/web/20261209003309/https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLII.pdf#page=219",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.deductions.utility
        # The payments read here, for heating and for cooling, are Kentucky's.
        payments = ["ky_liheap", "ky_liheap_cooling"]
        this_year = add(spm_unit, period.this_year, payments)
        # An amount for the year before counts only if it was entered. The model
        # doesn't calculate one.
        simulation = spm_unit.simulation
        entered = [
            payment
            for payment in payments
            if period.last_year
            in simulation.get_holder(payment).get_input_periods(simulation.branch_name)
        ]
        last_year = add(spm_unit, period.last_year, entered)
        threshold = p.energy_assistance_threshold
        return (this_year > threshold) | (last_year > threshold)
