from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_countable_income import (
    counts_earnings,
    is_adult_or_known_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class ct_c4k_meets_activity_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Meets Connecticut Care 4 Kids activity test"
    reference = "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-04/"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k.age_threshold
        person = spm_unit.members
        # A dependent can also be the parent of a child in care.
        child = person("ct_c4k_eligible_child", period) & has_parent_ids(
            person, period.this_year
        )
        parent = is_parent_of_child_in_spm_unit(person, period.this_year, child)
        applicant = person("is_tax_unit_head_or_spouse", period.this_year) | parent
        # Care is granted "to allow parents to participate" in work
        # (17b-749-04(e)(2)). The work of a family member under 18 who isn't a
        # parent doesn't count, just as their earnings don't. Specified service
        # and farm work needs entries that show the parent.
        # A loss in one business does not cancel work in another.
        working = person("employment_income", period) > 0
        working |= person("self_employment_income", period) > 0
        working &= counts_earnings(person, period)
        other_work = person("sstb_self_employment_income", period) > 0
        other_work |= person("farm_operations_income", period) > 0
        working |= other_work & is_adult_or_known_parent(person, period)
        employed = spm_unit.any(applicant & working)
        in_tfa = spm_unit("ct_tfa_eligible", period)
        teen_parent_in_school = spm_unit.any(
            person("is_parent", period.this_year)
            & person("is_in_k12_school", period.this_year)
            & (person("age", period.this_year) < p.teen_parent)
        )
        return employed | in_tfa | teen_parent_in_school
