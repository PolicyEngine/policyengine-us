from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_step_parent_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


class in_is_child_or_ward_of_filer(Variable):
    value_type = bool
    entity = Person
    label = (
        "Child or ward of a filer for the Indiana additional dependent child exemption"
    )
    documentation = (
        "Whether the person is a son, daughter, stepson or stepdaughter "
        "(including an adopted child or a foster child who lived with the "
        "filer all year) of the head or, on a joint return, the spouse, or a "
        "child for whom a filer is the legal guardian. Defaults to whether a "
        "named parent or their co-resident spouse is a filer, or the person is "
        "an adopted child of a filer, and to true when the person has no "
        "parent ids (the relationship is unknown). Set this to true for a "
        "full-year foster child or a ward whose parent ids name someone else."
    )
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-1-3.5",  # (a)(5)(A)-(B)
        "https://www.in.gov/dor/files/ib117.pdf#page=3",
        "https://forms.in.gov/Download.aspx?id=17336#page=26",
        "https://forms.in.gov/Download.aspx?id=17311#page=1",
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        first, second = tax_unit_parent_indices(person, period)
        names_filer = np.where(first >= 0, filer[first], False) | np.where(
            second >= 0, filer[second], False
        )
        adopted = person("in_is_adopted_child_of_filer", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # Finding a stepparent needs values that start then.
            return names_filer | adopted | ~has_parent_ids(person, period)
        # A named parent may file separately from the claiming stepparent.
        step = medicaid_step_parent_index(person, period)
        unit = person.tax_unit.reference_entity.members_entity_id
        step_filer = (step >= 0) & filer[step] & (unit[step] == unit)
        return names_filer | step_filer | adopted | ~has_parent_ids(person, period)
