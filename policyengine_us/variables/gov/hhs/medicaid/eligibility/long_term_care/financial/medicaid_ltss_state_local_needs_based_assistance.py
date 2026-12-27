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
        "budget. Under federal SSI methodology (20 CFR § 416.1124(c)(2) and "
        "42 U.S.C. § 1396a(r)(2), governing over 55 Pa. Code § 181.131(b); "
        "see us-pa:medicaid-ltss-state-local-needs-based-aid), Pennsylvania "
        "likewise excludes wholly state- or locally-funded needs-based "
        "assistance from countable unearned income in the MNO spenddown "
        "budget."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=195",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-K/section-416.1124",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.131.html",
    )
