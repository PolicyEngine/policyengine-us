from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.tax_unit._cohabiting_spouses import (
    has_cohabiting_spouse_in_separate_tax_unit,
)


class head_of_household_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for head of household filing status"
    # PDF pages 14-15
    reference = "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=14"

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
        cohabiting_separate_filer = has_cohabiting_spouse_in_separate_tax_unit(
            tax_unit, period
        )
        # IRC 7703(b) "considered unmarried" applies to the taxpayer (head or
        # spouse), not to dependents. A separated dependent must not trigger
        # the 7703(b) child-only qualifying-person path.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_separated = tax_unit.any(is_head_or_spouse & person("is_separated", period))
        # Qualifying children and permanently disabled dependents can count.
        is_qualifying_child = person("is_qualifying_child_dependent", period)
        is_disabled_dependent = person(
            "is_permanently_and_totally_disabled", period
        ) & person("is_tax_unit_dependent", period)
        # Qualifying relatives only count if related per IRC 2(b)(3)
        is_qualifying_relative = person("is_qualifying_relative_dependent", period)
        is_related = person("is_related_to_head_or_spouse", period)
        is_hoh_qualifying = (
            is_qualifying_child
            | is_disabled_dependent
            | (is_qualifying_relative & is_related)
        )
        household = person.household.reference_entity.members_entity_id
        is_head = person("is_tax_unit_head", period)
        heads_household = person.tax_unit.max(where(is_head, household, -1))
        lives_with_head = household == heads_household
        # A dependent parent can qualify through a separate home.
        is_parent = person("is_parent_of_filer_or_spouse", period).copy()
        for parent in tax_unit_parent_indices(person, period):
            is_parent[parent[is_head & (parent >= 0)]] = True
        has_qualifying_person = tax_unit.any(
            is_hoh_qualifying & (lives_with_head | is_parent)
        )
        # IRC 7703(b) treated-unmarried status supports HoH only through the
        # child-abode path, not the broader qualifying-relative route.
        # IRC 7703(b)(1) further requires the taxpayer to file a separate
        # return: a JOINT filer who is separated cannot claim HoH because
        # the joint return forecloses the "considered unmarried" path.
        # IRC 7703(b)(1) needs a child in the home for more than half the year,
        # and 7703(b)(3) needs the spouse out of the household for the last
        # six months.
        resident_child = is_qualifying_child & person(
            "eitc_child_lived_with_taxpayer_more_than_half_year", period
        )
        treated_unmarried_qualifies = tax_unit.sum(resident_child) > 0
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        surviving_spouse = tax_unit("surviving_spouse_eligible", period)
        eligible = ~married & ~cohabiting_separate_filer & ~surviving_spouse
        unmarried_qualifies = has_qualifying_person & ~is_separated
        # Spouses who file separately can qualify when they live apart.
        separated_qualifies = treated_unmarried_qualifies & is_separated & lived_apart
        return eligible & (unmarried_qualifies | separated_qualifies)
