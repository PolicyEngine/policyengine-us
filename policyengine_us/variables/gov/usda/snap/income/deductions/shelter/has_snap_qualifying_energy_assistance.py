from policyengine_us.model_api import *


class has_snap_qualifying_energy_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has energy assistance that counts for the SNAP heating allowance"
    documentation = (
        "Whether the household has more than $20 a year of energy assistance (LIHEAP) "
        "that counts in this month for the SNAP standard utility allowance. An entry "
        "for a month decides that month and doesn't carry over to later months. A "
        "yearly amount of assistance, entered or calculated, doesn't show in which "
        "months it counts, so it isn't read. Kentucky starts the allowance in the "
        "month after the approval and keeps it through the certification period. For "
        "a first approval in December, enter false through December and true from the "
        "next January. For an approval in the year before, enter true for the months "
        "in which it still counts. Without an entry, no assistance counts. But where "
        "it could give the allowance, water and sewage bills then still count as two "
        "utilities, and other actual bills only up to that allowance. In a run of "
        "several households, an entry for one is an entry of false for the others. "
        "Only the states that are true in standard_with_energy_assistance read this, "
        "and where the law asks for an elderly or disabled member, an entry doesn't "
        "replace that condition."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        # MS 5500(B).
        "https://web.archive.org/web/20261209003309/https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLII.pdf#page=219",
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to the months after it.
        return False
