from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ky_ccap_may_be_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Adult dependent, or their spouse, who may be a Kentucky CCAP caretaker"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 1-3, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Section 1(1), (28): an adult dependent of the child's tax unit can be
        # the child's parent. When nobody is a known caregiver, their income
        # and that of their spouse at home count, but not their work hours.
        # This can include nonparents.
        year = period.this_year
        role = person("ky_ccap_is_applicant_or_responsible_adult", period)
        child = person("ky_ccap_eligible_child", period)
        known = (role == 1) | ((role == -1) & is_parent_of_any(person, year, child))
        adult = person("is_adult", year)
        filer = person("is_tax_unit_head_or_spouse", year)
        has_child = person.spm_unit.any(child) & person.tax_unit.any(child)
        dependent = has_child & adult & ~filer
        # As in ky_ccap_is_caretaker, an eligible child does not bring in their
        # own spouse and, if under 18, is not taken as somebody's spouse.
        presumed = dependent & (role == -1) & ~child
        presumed_spouse = (_ssi_couple_total(person, year, presumed) > 0) & (
            ~child | filer | adult
        )
        return (
            (role == -1) & ~person.spm_unit.any(known) & (dependent | presumed_spouse)
        )
