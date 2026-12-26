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
        "in which it still counts. From August 2025 to June 2026, an entry of true for "
        "a household without an elderly or disabled member is only for one that was "
        "certified before July 4, 2025. Enter false from its next recertification. "
        "Without an entry, no assistance counts. But where it could give the "
        "allowance, water and sewage bills then still count as two utilities, and "
        "other actual bills only up to that allowance. Whoever enters this for one "
        "household has to enter it for every household in the run, for all of them by "
        "month or for all of them by year: once one has an entry, the others read as "
        "false, and one with assistance can then get less than without any entry "
        "(policyengine-core issue 810). Only the states that are true in "
        "standard_with_energy_assistance read this, and where the law asks for an "
        "elderly or disabled member, an entry doesn't replace that condition."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        "https://web.archive.org/web/20260221193826/https://www.fns.usda.gov/snap/admin/energy-assistance-payments",
        # MS 5500(B).
        "https://web.archive.org/web/20261209003309/https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLII.pdf#page=219",
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to the months after it.
        return False
