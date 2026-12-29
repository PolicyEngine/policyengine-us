from policyengine_us.model_api import *


class count_529_contribution_beneficiaries(Variable):
    value_type = int
    entity = Person
    label = "Number of beneficiaries to 529 college savings plan contributions"
    definition_period = YEAR
    documentation = (
        "In Colorado, omit dependent counts. On a joint return, count each "
        "shared beneficiary once, on one spouse only. On a nonjoint return, "
        "use the filer’s count even with a return total. Supplied tax roles "
        "or an explicit head take precedence. Otherwise, use the only "
        "nondependent adult with positive annual earned income. If still unclear, the "
        "head or payer counts, or the largest eligible count with a total. "
        "Enter co_collegeinvest_contributions_over_limit for excess payments "
        "to individual beneficiaries that a combined limit could hide."
    )
    reference = (
        # C.R.S. § 39-22-104(4)(i)(II)(B)–(C).
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=392",
        # Colorado Revenue, November 2026, pp. 2–3.
        "https://tax.colorado.gov/sites/default/files/2026-11/ITT_CollegeInvest_Contribution_Subtraction_Nov_2026.pdf#page=2",
    )
