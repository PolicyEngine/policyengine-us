from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP as MINOR_PARENT_GAP,
    group_member_indices,
)
from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    accounted_children,
    ccap_family,
    ccap_parent_activity,
    excludes_filer,
)


class ak_ccap_parent_in_eligible_activity(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Each parent meets Alaska CCAP activity requirement"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=184"

    def formula(spm_unit, period, parameters):
        # Manual §4070-3 D requires EACH parent to be engaged in an eligible
        # activity. We don't track job search, training, jury duty, or CC24
        # incapacity at the moment — fall back to the federal CCDF activity
        # test (meets_ccdf_activity_test) so units flagged there are
        # treated as meeting the AK requirement. We also don't check the
        # self-employment minimum-wage threshold at the moment.
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        settled, parents, _ = ccap_family(person, period, parameters)
        required = where(settled, parents, is_head_or_spouse)
        # §4070-3 D applies even to a dependent parent. First account for
        # everyone already naming this adult, including grown children.
        year = period.this_year
        own = person("own_children_in_household", year)
        unclear = person.filled_array(False)
        if period.start.year >= FIRST_MODELED_YEAR and np.any(own > 0):
            remaining = own - accounted_children(person, year)
            # A negative answer rules out both filers. A positive answer
            # already accounts for the sole filer on a single return.
            skip_filer = excludes_filer(person, year) | (
                person("is_parent_of_filer_or_spouse", year)
                & (person.tax_unit.sum(is_head_or_spouse) == 1)
            )
            tax_unit = person.tax_unit.reference_entity.members_entity_id
            age = person("age", year)
            first = person("parent_1_id", year)
            second = person("parent_2_id", year)
            ids = person("person_id", year)
            eligible = person("ak_ccap_child_eligible", period)
            unit = spm_unit.members_entity_id
            other = np.zeros(person.count, dtype=int)
            matches = np.zeros(person.count, dtype=int)
            minors = np.zeros(person.count, dtype=int)
            in_care = person.filled_array(False)
            named_other_parent = person.filled_array(False)
            named_id = where(first != 0, first, second)
            for member in group_member_indices(person.household):
                # A blank slot can belong to this person only once. Do not
                # impose the usual 15-year gap on a reported relationship.
                available = (
                    (member >= 0)
                    & (age > age[member])
                    & ~(
                        skip_filer
                        & is_head_or_spouse[member]
                        & (tax_unit == tax_unit[member])
                    )
                    & ((first[member] == 0) | (second[member] == 0))
                    & ((ids == 0) | ((ids != first[member]) & (ids != second[member])))
                )
                match = eligible[member] & (unit == unit[member])
                in_care |= available & match
                named_other_parent |= (
                    available
                    & match
                    & (named_id[member] != 0)
                    & (named_id[member] != first)
                    & (named_id[member] != second)
                    & (age - age[member] >= MINOR_PARENT_GAP)
                )
                matches += available & match
                other += available & ~match
                minors += available & ~match & (age[member] < 18)
            by_count = (age >= 18) & in_care & (remaining > other)
            # §4070-4 A.2.e: distinguish a minor co-parent from the
            # working parent's own child. A blank count proves nothing.
            by_count |= (
                (age >= 14)
                & (age < 18)
                & settled
                & ~person("is_in_k12_school", year)
                & named_other_parent
                & (remaining == 1)
                & (matches + other == 1)
            )
            covers = remaining >= matches + other
            # Two adults less than 15 years apart who each count one child share
            # the sole unlinked minor. With a larger gap the younger can be the
            # older one's child.
            adult = person("is_adult", year)
            counted = adult & (remaining == 1)
            shared = (
                (spm_unit.sum(counted) == 2)
                & (spm_unit("spm_unit_size", year) == 3)
                & spm_unit.any(~adult & eligible & (first == 0) & (second == 0))
                & (
                    spm_unit.max(where(counted, age, -np.inf))
                    - spm_unit.min(where(counted, age, np.inf))
                    < PARENT_AGE_GAP
                )
            )
            pair = counted & spm_unit.project(shared)
            new = (by_count | pair) & ~required
            unclear = new & (
                (~pair & ~covers)
                | (
                    person("is_disabled", year)
                    | (person("social_security_disability", year) > 0)
                )
            )
            unclear |= (
                ~required
                & (age >= 18)
                & in_care
                & (remaining > 0)
                & (remaining <= other)
                & (minors > 0)
            )
            required |= new & ~unclear
        individually_eligible = ccap_parent_activity(person, period)
        stays = spm_unit.project(spm_unit.any(unclear & ~individually_eligible))
        individually_eligible = where(
            stays,
            ccap_parent_activity(person, period, business_evidence=False),
            individually_eligible,
        )
        n_parents = spm_unit.sum(required)
        n_failing_parents = spm_unit.sum(required & ~individually_eligible)
        all_parents_qualify = (n_parents >= 1) & (n_failing_parents == 0)
        # Manual §4070-3 D requires each parent in the family to be in an eligible activity.
        # We fall back to the federal CCDF activity test for activities not separately modeled
        # (job search, training, CC24 incapacity), which can be slightly broader than Alaska's
        # strict "each parent" test. Documented simplification.
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        return all_parents_qualify | fallback
