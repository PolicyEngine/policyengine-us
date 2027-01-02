from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person.is_parent_or_grandparent_of_filer_or_spouse import (
    parent_of_filer_or_spouse,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    relationship_to_head,
    shares_marital_unit_with_spouse,
)


class head_of_household_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for head of household filing status"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#b",
        "https://www.law.cornell.edu/cfr/text/26/1.2-2#b_4",
        "https://www.law.cornell.edu/uscode/text/26/7703#b",
    )

    def formula(tax_unit, period, parameters):
        # tax_unit_married is true iff a spouse is present in this tax unit.
        # JOINT filers have the spouse in the same unit (married=true);
        # MFS filers have the spouse in a separate unit (married=false).
        # We use this signal to distinguish the IRC 7703(b) treated-unmarried
        # path (MFS, married=false) from a stray is_separated=true on a
        # JOINT filer (married=true), without reading filing_status and
        # creating a circular dependency through filing_status -> hoh_eligible.
        married = tax_unit("tax_unit_married", period)
        person = tax_unit.members
        # IRC 7703(b) "considered unmarried" applies to the taxpayer (head or
        # spouse), not to dependents. A separated dependent must not trigger
        # the 7703(b) child-only qualifying-person path.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_separated = tax_unit.any(is_head_or_spouse & person("is_separated", period))
        is_qualifying_child = person("is_irs_qualifying_child", period)
        # IRC 2(b)(3)(B) rules out a dependent who qualifies only by living
        # with the filer (152(d)(2)(H)) or only through a multiple support
        # agreement (152(d)(3)).
        related_relative = (
            person("is_qualifying_relative_dependent", period)
            & person("is_related_to_head_or_spouse", period)
            & ~person("is_claimed_under_multiple_support_agreement", period)
        )
        lived_with_filer = person(
            "eitc_child_lived_with_taxpayer_more_than_half_year", period
        )
        # IRC 2(b)(1)(B) permits a separate home for a parent, including a
        # grandparent who legally adopted the filer (26 CFR 1.2-2(b)(4)).
        grandparent = person("is_grandparent_of_filer_or_spouse", period)
        nonresident_grandparent = grandparent & ~lived_with_filer
        if nonresident_grandparent.any():
            parent = parent_of_filer_or_spouse(person, period)
            related_relative &= ~nonresident_grandparent | parent
        # Under IRC 2(b)(1)(A), a newly inferred head marked as a
        # dependent cannot qualify by counting themselves.
        inferred_head = person("inferred_tax_unit_head", period) & is_head_or_spouse
        has_qualifying_person = tax_unit.any(
            (is_qualifying_child | related_relative) & ~inferred_head
        )
        # IRC 7703(b) treated-unmarried status supports HoH only through the
        # child-abode path, not the broader qualifying-relative route.
        # IRC 7703(b)(1) further requires the taxpayer to file a separate
        # return: a JOINT filer who is separated cannot claim HoH because
        # the joint return forecloses the "considered unmarried" path.
        # IRC 7703(b)(1) needs a child in the home for more than half the year,
        # and 7703(b)(3) needs the spouse out of the household for the last
        # six months.
        # Preserve the ordinary-age condition even when disability waives age.
        resident_child = (
            is_qualifying_child
            & person("is_qualifying_child_dependent", period)
            & lived_with_filer
        )
        if is_separated.any():
            # A dependent child of any age can satisfy IRC 7703(b)(1)
            # while another relative qualifies the filer under IRC 2(b).
            own_child, other_relative = relationship_to_head(person, period)
            # IRC 152(f)(1)(A) includes stepchildren even when the spouse
            # lives elsewhere and files a separate return.
            paired_head = person(
                "is_tax_unit_head", period
            ) & shares_marital_unit_with_spouse(person, period)
            person_id = person("person_id", period)
            other_id = person.marital_unit.sum(person_id) - person_id
            spouse_id = tax_unit.project(tax_unit.sum(where(paired_head, other_id, 0)))
            stepchild = (spouse_id != 0) & (
                (person("parent_1_id", period) == spouse_id)
                | (person("parent_2_id", period) == spouse_id)
            )
            own_child = own_child | stepchild
            # A foster placement under IRC 152(f)(1)(C) can coexist with
            # both natural parent IDs. Residence is tested separately.
            name = "is_in_foster_care"
            months = period.get_subperiods(MONTH)
            foster_child = np.any([person(name, month) for month in months], axis=0)
            # Another family's entry stores false for people without an answer.
            # Carry each person's last explicit answer into January, even a no.
            unanswered = ~reported(person, name, months[0])
            simulation = person.simulation
            inputs = simulation.get_holder(name).get_input_periods(
                simulation.branch_name
            )
            for month in sorted(
                (entry for entry in inputs if entry.start < months[0].start),
                key=lambda entry: entry.start,
                reverse=True,
            ):
                answered = reported(person, name, month)
                foster_child = foster_child | (
                    unanswered & answered & person(name, month)
                )
                unanswered = unanswered & ~answered
            other_relative = other_relative & ~stepchild & ~foster_child
            # Missing parent links can also describe a dependent adult child.
            possible_child = ~other_relative & ~fails_child_relationship_test(
                person, period
            )
            has_dependent_child = tax_unit.any(
                (own_child | possible_child)
                & lived_with_filer
                & (
                    is_qualifying_child
                    | person("is_qualifying_relative_dependent", period)
                )
            )
            # IRC 7703(b)(1) also counts a child in the home whom the parent
            # elsewhere claims under a release (IRC 152(e)).
            released = person("is_tax_unit_dependent", period) & np.any(
                [
                    (claiming >= 0) & (home < 0)
                    for claiming, home in zip(
                        tax_unit_parent_indices(person, period),
                        co_resident_parent_indices(person, period),
                    )
                ],
                axis=0,
            )
            has_released_child = tax_unit.any(
                person("is_tax_unit_head", period)
                & (linked_child_count(person, period, released) > 0)
            )
            # IRC 7703(a)(2) treats a filer under a decree as unmarried.
            under_decree = tax_unit.any(
                is_head_or_spouse & person("is_separated_under_decree", period)
            )
            resident_child &= ~other_relative | tax_unit.project(
                has_dependent_child | has_released_child | under_decree
            )
        treated_unmarried_qualifies = tax_unit.sum(resident_child) > 0
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        surviving_spouse = tax_unit("surviving_spouse_eligible", period)
        # 26 USC 2(b)(1) and 7703(b)(3) exclude spouses sharing the home.
        unmarried_qualifies = (
            has_qualifying_person
            & ~married
            & ~is_separated
            & ~tax_unit("files_apart_from_resident_spouse", period)
        )
        # ~married masks the JOINT-with-is_separated=true case: a JOINT
        # filer cannot use IRC 7703(b)(1) because they have not filed a
        # separate return. MFS filers (spouse in a different tax unit) have
        # married=false and continue to qualify via this branch.
        separated_qualifies = (
            treated_unmarried_qualifies & is_separated & ~married & lived_apart
        )
        return (unmarried_qualifies | separated_qualifies) & ~surviving_spouse
