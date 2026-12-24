from policyengine_us.model_api import *


class ky_ccap_is_applicant_or_responsible_adult(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "Kentucky CCAP applicant or responsible adult"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.KY
    documentation = (
        "For the income and activity tests, report true (1) for the applicant "
        "or another resident natural parent, adoptive parent, stepparent, or "
        "spouse of a caregiver acting in loco parentis. Report false (0) for "
        "other members. A monthly report applies only to that month. An annual "
        "report sets every month. When one simulation holds an annual report for "
        "one household and a monthly report for another, the monthly report can "
        "carry into later omitted months and the annual report can be lost. "
        "Entering all twelve months for everyone avoids both. For each "
        "omitted role (-1), the model uses known caregivers and their spouses. "
        "If it cannot identify a caregiver, it uses the adults in the child's "
        "tax unit and their spouses in the same home. It also adds an adult in "
        "another tax unit whose own_children_in_household can only mean the "
        "unit's children. Report false for a grandparent who is counted because "
        "that input includes a grown child."
    )
    reference = (
        # PDF pages 1-3
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Prevent Core from carrying a previous month's report forward. This
        # cannot undo a value Core stores for an omitted month when another
        # household has an annual report.
        return -1
