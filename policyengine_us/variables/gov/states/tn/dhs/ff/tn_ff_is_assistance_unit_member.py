from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    adult_parent,
    grown_pupil,
    is_dependent_child,
    outside_relative,
    receives_ssi,
)


class tn_ff_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Tennessee Families First assistance unit member"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Enter false for a relative who declines to join or lives beside a "
        "parent, a student who will not graduate before 19, or a penalized "
        "parent. For a penalized parent or a parent without qualifying status "
        "beside an excluded relative, enter own_children_in_household or a "
        "parent ID on the child. Missing school evidence does not identify a "
        "pupil. Before July 2010, if all children name two absent parents, "
        "we assume another adult out of school provides care instead of a "
        "grown secondary pupil. Enter membership and tn_ff_is_included_caretaker "
        "explicitly if the pupil provides care. Incomplete links keep the "
        "usual adult fallback. "
        "If a grandmother counts her grown daughter, enter the grandmother's "
        "person ID as a parent ID on the daughter."
    )
    defined_for = StateCode.TN
    reference = (
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.18%20Families%20First%20Authorization%20And%20Case%20Management.pdf#page=4",
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.03%20Families%20First%20Technical%20Eligibility.pdf#page=2",
        "https://www.tn.gov/content/dam/tn/human-services/documents/TANF%20State%20Plan%202024%20Signed%207.2.2024.pdf#page=2",
    )

    def formula(person, period, parameters):
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        return eligible_status & ~receives_ssi(person, period)

    def formula_2008_11_01(person, period, parameters):
        eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        child = is_dependent_child(person, period, parameters)
        pupil = grown_pupil(person, period, parameters, child)
        return eligible & ~receives_ssi(person, period) & ~pupil

    def formula_2010_07_01(person, period, parameters):
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        child = is_dependent_child(person, period, parameters)
        parent = adult_parent(person, period, child)
        relative = outside_relative(person, period, child, parent, parameters)
        return eligible_status & ~receives_ssi(person, period) & ~relative
