from policyengine_us.model_api import *


class has_snap_qualifying_energy_assistance(Variable):
    # Core fills omitted households in an input array with the default.
    value_type = int
    default_value = -1
    entity = SPMUnit
    label = "Has energy assistance that counts for the SNAP heating allowance"
    documentation = (
        "Whether the household has more than $20 a year of energy assistance (LIHEAP) "
        "that counts in this month for the SNAP standard utility allowance. A "
        "yearly amount of assistance, entered or calculated, doesn't show in which "
        "months it counts, so it isn't read. Kentucky starts the allowance in the "
        "month after the approval and keeps it through the certification period. For "
        "a first approval in December, enter false through December and true from the "
        "next January. For an approval in the year before, enter true for the months "
        "in which it still counts. From August 2025 to June 2026, an entry of true for "
        "a household without an elderly or disabled member is only for one that was "
        "certified before July 4, 2025. In every state that reads this entry, "
        "enter false for households without such a member from their first month "
        "if they applied on or after July 4, 2025, or from their next recertification "
        "if certified earlier. If the state ends the allowance sooner because it "
        "knows the household's utility costs, as USDA permits, enter false from "
        "that month. "
        "Enter true (1) or false (0) for all twelve months. A yearly entry sets "
        "all twelve unless a month has its own entry, which takes precedence. "
        "A monthly answer does not carry forward. For January approval with "
        "coverage through December, enter false for January and true for each "
        "month from February through December, or true for the year and false "
        "for January. The end of coverage is not inferred. "
        "If any month is missing (-1), the household keeps the previous "
        "utility calculation for the whole year. A home with a member who can't get "
        "SNAP because of immigration status keeps it too. Only the states that are true in "
        "standard_with_energy_assistance read this, and where the law asks for an "
        "elderly or disabled member, an entry doesn't replace that condition."
        " In every state, if a household without an elderly or disabled member "
        "first applies on or after July 4, 2025, enter false from its first month, "
        "even if that is July 2025. The model uses the first day of the month, "
        "so a true entry can still give the allowance in July."
        " Georgia gives the allowance at an application or recertification in the "
        "month of a payment or the 12 months after it: enter true for the months of "
        "such a certification period. Georgia applies its rules without a "
        "full year of entries, so a missing month counts as false there, and a member "
        "who can't get SNAP because of immigration status changes nothing "
        "(full_year_entries_required)."
        " Every other state with a heating and cooling allowance reads this entry "
        "from October 2021. As in Georgia, a missing month counts as false and no "
        "full year of entries is needed. Enter true for the month of a payment of "
        "more than $20 a year and the next 12 months. A payment in March 2025 "
        "counts through March 2026 if the household remains eligible."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        "https://web.archive.org/web/20260221193826/https://www.fns.usda.gov/snap/admin/energy-assistance-payments",
        # MS 5500(B).
        "https://web.archive.org/web/20261209003309/https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLII.pdf#page=219",
        "https://pamms.dhs.ga.gov/dfcs/snap/3617/",
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to the months after it.
        return -1
