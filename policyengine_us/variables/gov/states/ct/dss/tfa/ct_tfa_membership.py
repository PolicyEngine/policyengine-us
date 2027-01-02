from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


class CTTFARole(Enum):
    NOT_STATED = "Not stated"
    NONRECIPIENT_CARETAKER = "Relative applying for the child alone"
    EXCLUDED_GROWN_CHILD = "Grown child outside the assistance unit"
    PARTICIPATING_CARETAKER = "Participating caretaker"


class ct_tfa_role(Variable):
    value_type = Enum
    possible_values = CTTFARole
    default_value = CTTFARole.NOT_STATED
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    label = "Connecticut TFA assistance unit role"
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=11"


class ct_tfa_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets Connecticut TFA child age and school requirements"
    defined_for = StateCode.CT
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=11"

    def formula(person, period, parameters):
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        pupil = person("is_in_secondary_school", period.this_year)
        return person("age_in_month", period) < where(
            pupil, limits.student, limits.non_student
        )


class ct_tfa_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Member of the Connecticut TFA assistance unit"
    defined_for = StateCode.CT
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=11"

    def formula(person, period, parameters):
        year = period.this_year
        role = person("ct_tfa_role", period)
        roles = role.possible_values
        linked = (person("co_resident_parent_1_index", year) >= 0) | (
            person("co_resident_parent_2_index", year) >= 0
        )
        # A blank for school doesn't show whether somebody of 18 has left it,
        # so they stay in until 19 unless the role says otherwise.
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        grown_child = linked & (person("age_in_month", period) >= limits.student)
        # A child whose parent nobody entered can be the filer's own.
        unlinked_child = person("ct_tfa_child", period) & ~has_parent_ids(person, year)
        filer = person("is_tax_unit_head_or_spouse", year)
        # When the grandmother claims the child, a separate filer's link
        # to her own mother cannot distinguish a mother from an older sister.
        # Identify the mother with the child's parent_1_id or parent_2_id,
        # her positive own_children_in_household, or ct_tfa_role set to
        # PARTICIPATING_CARETAKER for the months she participates.
        # One family's is_parent entry reads as false for all others, so
        # look at the links and the child count, too.
        protected = (
            person("is_parent", year)
            | (linked_child_count(person, year) > 0)
            | (person("own_children_in_household", year) > 0)
            | (filer & person.tax_unit.any(unlinked_child))
            | person("is_pregnant", year)
            | person("is_tax_unit_spouse", year)
            | (person.marital_unit.nb_persons() > 1)
        )
        return where(
            role == roles.NOT_STATED,
            ~grown_child | protected,
            role == roles.PARTICIPATING_CARETAKER,
        )


class ct_tfa_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Connecticut TFA assistance unit size"
    defined_for = StateCode.CT
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=11"

    def formula(spm_unit, period, parameters):
        # The standalone standards predate both federal TANF age limits.
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2010_07_01(spm_unit, period, parameters):
        excluded = spm_unit.sum(~spm_unit.members("ct_tfa_member", period))
        return max_(0, spm_unit("spm_unit_size", period.this_year) - excluded)
