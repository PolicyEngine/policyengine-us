from datetime import date

from policyengine_us.model_api import *


def monthly_status(person, period, name):
    """Keep a person's last monthly answer when another row fills a blank."""
    current = person(name, period)
    if period.start.date < date(2019, 11, 26):
        return current
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows or person.count % len(rows):
        return current

    def answer(row):
        entries = row.get(name)
        if not isinstance(entries, dict):
            return None
        # A yearly false supplied by the website is not a monthly stop.
        active = None
        for month in period.this_year.get_subperiods(MONTH):
            if month.start > period.start:
                break
            value = entries.get(str(month))
            if value is not None and (value or active is not None):
                active = bool(value)
        return active

    answers = [answer(row) for row in rows.values()]
    repeat = person.count // len(rows)
    entered = np.tile([a is not None for a in answers], repeat)
    values = np.tile([bool(a) for a in answers], repeat)
    return where(entered, values, current)


class me_ccap_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Outside the child's Maine CCAP family"
    definition_period = MONTH
    defined_for = StateCode.ME
    default_value = False
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf",
    )
    documentation = (
        "Give every person a unique nonzero person_id and enter a resident "
        "parent's or stepparent's ID as parent_1_id or parent_2_id on the "
        "child. Enter me_ccap_outside_family on each excluded person and "
        "is_in_foster_care on each foster child for each applicable month. "
        "After July true, enter August false to end that person's status. "
        "That false restores the ordinary inference. "
        "A blank cannot establish a return. An initial false is unspecified. "
        "Enter yes for an SPM unit member outside the "
        "child's family under Maine's family size chart (§3.C.2, now §2). "
        "Include an unmarried partner with no child in common and that "
        "partner's own children. Do not mark the child's other parent, a "
        "spouse or a registered domestic partner. With a legal guardian, "
        "foster parent or relative or close friend raising the child under "
        "a Child Protective Services plan, mark the carer and everyone "
        "else except the child. Under the earlier chart this also covers "
        "an adult acting in loco parentis when neither parent lives with "
        "the child. Through June 2024 the model infers this from two "
        "known absent parents. From January 2020 a resident adult's "
        "own-child count overrides that inference only if it covers every "
        "eligible child after allowing for other possible children in the "
        "household (§1(58) includes stepparents). From December 2019 it "
        "does so if nobody else lives with the adult and the child. A YES in "
        "me_ccap_guardian keeps the inference. July 2024 is a proxy "
        "for the chart change. "
        "Only the child's income counts. Omit an "
        "outside child's bill from spm_unit_pre_subsidy_childcare_expenses. "
        "Use separate SPM units for children in care from different families."
    )
