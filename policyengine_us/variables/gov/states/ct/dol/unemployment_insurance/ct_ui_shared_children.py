from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    parent_id_links,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


class ct_ui_shared_children(Variable):
    documentation = """
    Children either filer can count under § 31-234. A child designated
    to one filer stays with that filer. The head claims first, and only shared
    children pass to the spouse in paid weeks in which the head isn't paid.
    """

    value_type = int
    entity = Person
    label = "Connecticut UI children shared by the filers"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        age = person("age", period)
        # § 31-234 counts the claimant's "children or stepchildren", and
        # Vaccarella v. Fusari reads "children" to include those to whom the
        # claimant stands in loco parentis, whatever their parent ids name.
        in_loco_parentis_id = person("ct_ui_in_loco_parentis_claimant_id", period)
        person_id = person("person_id", period)
        names_filer, names_others = parent_id_links(person, period)
        # With one id or none, no parent shared with a filer and no parent who
        # is another tax-unit member, a dependent younger than the older filer
        # and not marked as a filer's parent or grandparent stands in for a
        # child.
        filer_age = tax_unit.max(where(head_or_spouse, age, 0))
        unlinked_child = (
            ~names_others
            & (age < filer_age)
            & ~person("is_parent_of_filer_or_spouse", period)
            & ~person("is_grandparent_of_filer_or_spouse", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        age_eligible = child_age_eligible(person, period, p)
        # A designation that names the head or spouse takes the child out of
        # the shared count and, if the child qualifies, credits it to that
        # person alone, so the other spouse never counts it. A designation
        # that names anyone else credits no one and leaves the child to the
        # parent ids.
        designation_names_filer = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            designation_names_filer |= (
                (member >= 0)
                & (in_loco_parentis_id == person_id[safe])
                & head_or_spouse[safe]
            )
        claimant_child = (
            is_dependent & (names_filer | unlinked_child) & ~designation_names_filer
        )
        return tax_unit.sum(claimant_child & age_eligible)


def child_age_eligible(person, period, p):
    age = person("age", period)
    disabled = person("is_disabled", period)
    student = person("is_full_time_student", period)
    return (
        (age < p.age_limit.child) | ((age < p.age_limit.student) & student) | disabled
    )
