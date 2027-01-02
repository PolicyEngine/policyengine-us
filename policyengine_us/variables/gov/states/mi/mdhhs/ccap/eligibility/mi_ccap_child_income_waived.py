from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def _filing_apart(person, year, head_or_spouse, first, second):
    """Identify two cohabiting spouses on distinct returns in one household."""
    household = person.household
    reports_spouse = (
        head_or_spouse
        & (person.marital_unit.nb_persons() == 1)
        & person.tax_unit("cohabitating_spouses", year)
    )
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    highest = household.max(where(reports_spouse, tax_unit, -1))
    related = reports_spouse & (
        ((first >= 0) & reports_spouse[first])
        | ((second >= 0) & reports_spouse[second])
    )
    return (
        reports_spouse
        & (household.sum(reports_spouse) == 2)
        & (household.sum(reports_spouse & (tax_unit == highest)) == 1)
        & ~household.any(related)
    )


class mi_ccap_child_income_waived(Variable):
    value_type = bool
    entity = Person
    label = "Child qualifies for a Michigan CDC income waiver"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 4, 15-17
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=15",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        year = period.this_year
        # The foster care category follows the child with the active case.
        foster_care = person("is_in_foster_care", period)
        # An open protective services case and FIP receipt cover every child in
        # the unit, and homelessness covers everyone in the household.
        protective_services = spm_unit.any(
            person("receives_or_needs_protective_services", year)
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        fip_enrolled = spm_unit("is_tanf_enrolled", period)
        homeless = person.household("is_homeless", year)
        other_waiver = foster_care | protective_services | fip_enrolled | homeless
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        if not p.child_specific_payments:
            return other_waiver | spm_unit.any(receives_ssi)

        # BEM 703 p. 4: a child's parents and stepparents in the home are its
        # parents or substitute parents. If none lives there, the applicant is.
        # A shared return, the yearly SSI spouse link or two separate
        # returns reporting cohabiting spouses identify a spouse.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        filer_receives_ssi = person.tax_unit.any(head_or_spouse & receives_ssi)
        spouse = person("ssi_co_resident_spouse_index", year)
        first, second = co_resident_parent_indices(person, year)
        household = person.household
        filing_apart = _filing_apart(person, year, head_or_spouse, first, second)
        couple_receives_ssi = (
            receives_ssi
            | (head_or_spouse & filer_receives_ssi)
            | ((spouse >= 0) & receives_ssi[spouse])
            | (filing_apart & household.any(filing_apart & receives_ssi))
        )
        linked_parent_receives_ssi = ((first >= 0) & couple_receives_ssi[first]) | (
            (second >= 0) & couple_receives_ssi[second]
        )
        # Without a linked parent in the home, the head or spouse of the
        # child's tax unit stands for the parent or the applicant, and a
        # spouse who files apart for the other parent or the stepparent.
        parent_receives_ssi = where(
            (first >= 0) | (second >= 0),
            linked_parent_receives_ssi,
            person.tax_unit.any(head_or_spouse & couple_receives_ssi),
        )
        dependent = person("is_tax_unit_dependent", year)
        # A count identifies children only when it covers every possible
        # remaining child, including adult children and nondependents.
        remaining = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        age = each_age_in_month(person, period)
        # The annual own-child count also covers the months before the
        # parent's 18th birthday. Test possible children in the current month.
        parent_age = (age >= 18) | (person("age", year) >= 18)
        months = np.rint(age * MONTHS_IN_YEAR)
        row = np.arange(person.count)
        for adult in household_member_indices(person):
            candidate = (
                (adult >= 0)
                & parent_age[adult]
                & couple_receives_ssi[adult]
                & (remaining[adult] > 0)
            )
            possible_child = (
                candidate
                & (adult != row)
                & (
                    (
                        (age < p.student_age_limit)
                        & ((person("age", year) < p.student_age_limit) | (age < 18))
                    )
                    | (months[adult] - months >= 15 * MONTHS_IN_YEAR)
                )
                & (first != adult)
                & (second != adult)
                & ((first < 0) | (second < 0))
            )
            parent_receives_ssi = parent_receives_ssi | (
                possible_child & (remaining[adult] >= household.sum(possible_child))
            )
        return other_waiver | receives_ssi | (dependent & parent_receives_ssi)
