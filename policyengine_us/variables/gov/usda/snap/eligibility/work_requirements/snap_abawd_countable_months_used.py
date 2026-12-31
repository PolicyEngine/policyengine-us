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
        "the model then assumes that all three months are used, with three "
        "exceptions. The count starts at zero for somebody whom one of these "
        "kept outside the limit in January: an area waiver, an age outside "
        "the limit in October of the year before too, a child in the "
        "household, or veteran status or former foster care until "
        "P.L. 119-21 ended these exceptions. So somebody who turned 53 in "
        "January 2024 or 55 in January 2025 keeps the count of three. "
        "If an area waiver ended "
        "in the last three months of the year before, only the months since "
        "then count as used. From July 2023 through December 2023 the count "
        "starts at zero for everybody. Any other exemption in January, such "
        "as unemployment pay or homelessness, can be new and keeps the count "
        "of three. So does a child in Alaska's exemption window, which opened "
        "after the limit had covered most adults in Anchorage from August to "
        "October 2025."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf",
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=12",
    )
