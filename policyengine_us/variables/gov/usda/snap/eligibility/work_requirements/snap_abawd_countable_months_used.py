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
        "the model then assumes that all three months are used, with four "
        "exceptions. The count starts at zero for somebody whom the time "
        "limit didn't cover in January, because of age, a child in the "
        "household, an area waiver or an exception that P.L. 119-21 ended. "
        "Age alone gives this only if the limit's ages in October of the "
        "year before left the person out too. Somebody who turned 53 in "
        "January 2024 or 55 in January 2025 keeps the count of three. "
        "Somebody who left the limit's ages earlier and is covered again "
        "starts at zero. "
        "If an area waiver ended "
        "in the last three months of the year before, only the months since "
        "then count as used. From July 2023 through December 2023 the count "
        "starts at zero for everybody. It also starts at zero in the month "
        "in which a State's own 36-month period starts "
        "(fixed_period_start_states), whatever was entered, and holds "
        "through December of that year. Two exemptions in January keep the "
        "count of three. One from work registration, such as unemployment "
        "pay, says nothing about the months before, unless a child under the "
        "age limit was at home in January too. And Alaska's exemption "
        "window opened after the limit had covered most adults in Anchorage "
        "from August to October 2025."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf",
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=12",
    )
