from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ky_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky CCAP caretaker for the income and activity tests"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        year = period.this_year
        role = person("ky_ccap_is_applicant_or_responsible_adult", period)
        child = person("ky_ccap_eligible_child", period)
        # Section 1(1), (11), (28): a dependent can be the child's parent.
        # Use parent links or own-child counts before estimating from tax roles.
        parent = is_parent_of_any(person, year, child)
        known = (role == 1) | ((role == -1) & parent)

        # Without a known caregiver, adults in the child's tax unit may be
        # applying, including a dependent parent. This can include nonparents.
        # Keep the tax-role estimate for standalone units without eligible children.
        filer = person("is_tax_unit_head_or_spouse", year)
        fallback = where(
            person.spm_unit.any(child),
            person.tax_unit.any(child) & (filer | person("is_adult", year)),
            filer,
        )
        # Section 1(28): the spouse of either kind of caregiver at home counts
        # too, even when filing separately. Someone reported not to be a
        # caregiver does not bring in a spouse. An eligible child who neither
        # heads a tax unit nor is a spouse in one does not bring in their own
        # spouse and, if under 18, is not taken as the caregiver's spouse.
        # An inferred marital unit can pair a parent with their adult child.
        # The co-resident spouse calculation rules out those parent links.
        not_only_child = ~child | filer
        can_be_spouse = not_only_child | person("is_adult", year)
        known_or_spouse = known | (
            (_ssi_couple_total(person, year, known) > 0) & can_be_spouse
        )
        presumed = fallback & (role == -1) & not_only_child
        presumed_spouse = (
            _ssi_couple_total(person, year, presumed) > 0
        ) & can_be_spouse
        estimated = where(
            person.spm_unit.any(known), known_or_spouse, fallback | presumed_spouse
        )
        return where(role == -1, estimated, role == 1)
