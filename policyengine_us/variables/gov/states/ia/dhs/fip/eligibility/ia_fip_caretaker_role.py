from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    is_or_is_married_to,
    parents_and_stepparents,
)
from policyengine_us.variables.gov.states.ia.dhs.fip.eligibility.ia_fip_reported_caretaker_role import (
    IAFIPCaretakerRole,
)


class ia_fip_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NONE
    label = "Iowa FIP caretaker's relationship and participation"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
    )
    documentation = (
        "Uses ia_fip_reported_caretaker_role when supplied. Otherwise a "
        "co-resident whom an eligible child's parent ids name is a parent, "
        "that parent's spouse whom no eligible child's ids name is a "
        "stepparent, and the head of a tax unit and the head's spouse are "
        "presumed to be the parents of another eligible person in it who is "
        "related and has no parent ids, even when minors themselves. If no adult in "
        "the child's tax unit lives with the child, the oldest person in the "
        "SPM unit is presumed to be the parent. The shared tax "
        "unit roles treat a second adult aged 19 or over as the spouse, so "
        "supply parent ids when that adult is the head's own child or parent. "
        "Supply them too for an unmarried parent in another tax unit, and when "
        "another adult, or an adult sibling, lives with a child whom someone "
        "elsewhere claims."
    )

    def formula(person, period, parameters):
        child = person("ia_fip_is_child", period)
        parent, stepparent = parents_and_stepparents(person, period, child)
        reported = person("ia_fip_reported_caretaker_role", period)
        r = IAFIPCaretakerRole
        derived = select(
            [parent, stepparent],
            [r.PARENT, r.STEPPARENT],
            default=r.NONE,
        )
        usual = where(reported == r.NOT_REPORTED, derived, reported.decode())
        applicant = person("ia_fip_separate_applicant", period)
        choice = person("ia_fip_separate_application", period.this_year)
        applying_parent = applicant & (choice != choice.possible_values.CHILD_ONLY)
        # A spouse outside this application still has a stepparent budget.
        step = is_or_is_married_to(person, applying_parent) & (
            (reported == r.NOT_REPORTED)
            | (reported == r.PARENT)
            | (reported == r.STEPPARENT)
        )
        selected = select(
            [applying_parent, step], [r.PARENT, r.STEPPARENT], default=r.NONE
        )
        return where(person.spm_unit.any(applicant), selected, usual)
