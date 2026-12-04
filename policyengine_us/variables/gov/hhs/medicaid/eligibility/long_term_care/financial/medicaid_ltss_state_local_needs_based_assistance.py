from policyengine_us.model_api import *


class medicaid_ltss_state_local_needs_based_assistance(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS state or local wholly funded needs-based assistance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Each person's own gross monthly unearned assistance based on need "
        "that is wholly funded by a State or political subdivision (not "
        "federally funded). This amount is a subset of "
        "medicaid_ltss_gross_unearned_income and defaults to zero. Under "
        "Virginia DMAS M1460.611 and 20 CFR 416.1124(c)(2), wholly state- "
        "or locally-funded needs-based assistance is excluded from countable "
        "unearned income in the SSI-related ABD Medically Needy spenddown "
        "budget. Under Pennsylvania 55 Pa. Code § 181.131(b), wholly state- "
        "or locally-funded needs-based assistance remains countable unearned "
        "income in the MNO spenddown budget, but—unlike federally funded "
        "needs-based income—remains eligible for the $20 monthly general "
        "income disregard."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=195",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-K/section-416.1124",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.131.html",
    )
