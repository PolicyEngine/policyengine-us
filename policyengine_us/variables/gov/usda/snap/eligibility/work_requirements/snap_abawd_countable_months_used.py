from policyengine_us.model_api import *


class snap_abawd_countable_months_used(Variable):
    value_type = int
    entity = Person
    label = "SNAP ABAWD countable months used before the start of the year"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Countable months that the person used before January 1 of the year, "
        "in the 36-month period that the State uses. A month counts if the "
        "person received SNAP for the full month while not exempt, not "
        "covered by a waiver and not meeting the work requirement "
        "(7 CFR 273.24(b)(1)). Leave out months through June 2023, and "
        "months that are no longer in the 36-month period. The model adds "
        "the countable months of the year itself. The entry holds only for "
        "the year it is entered for. The default, -1, means not entered: "
        "the model then assumes that all three months are used, except from "
        "July 2023 through December 2023, when the count starts at zero "
        "for everybody, and from the month in which a State's own 36-month "
        "period starts (fixed_period_start_states) through December of that "
        "year. There the count starts at zero whatever was entered."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf",
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=12",
    )
