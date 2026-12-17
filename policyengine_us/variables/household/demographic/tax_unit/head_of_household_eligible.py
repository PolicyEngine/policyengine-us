from policyengine_us.model_api import *


class head_of_household_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for head of household filing status"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#b",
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
        related_relative = person("is_qualifying_relative_dependent", period) & person(
            "is_related_to_head_or_spouse", period
        )
        residence = "eitc_child_lived_with_taxpayer_more_than_half_year"
        lived_with_filer = person(residence, period)
        # IRC 2(b)(1)(B) permits a separate home for a parent. A
        # grandparent must qualify as a resident relative under (A)(ii).
        grandparent = person("is_grandparent_of_filer_or_spouse", period)
        if np.any(related_relative & grandparent):
            # Use current membership only when annual residence is unknown.
            simulation = person.simulation
            holder = simulation.get_holder(residence)
            resident = lived_with_filer
            if period not in holder.get_input_periods(simulation.branch_name):
                home = person.household.reference_entity.members_entity_id
                head_home = person.tax_unit.max(
                    where(person("is_tax_unit_head", period), home, -1)
                )
                resident = home == head_home
            related_relative &= ~grandparent | resident
        has_qualifying_person = tax_unit.any(is_qualifying_child | related_relative)
        # IRC 7703(b) treated-unmarried status supports HoH only through the
        # child-abode path, not the broader qualifying-relative route.
        # IRC 7703(b)(1) further requires the taxpayer to file a separate
        # return: a JOINT filer who is separated cannot claim HoH because
        # the joint return forecloses the "considered unmarried" path.
        # IRC 7703(b)(1) needs a child in the home for more than half the year,
        # and 7703(b)(3) needs the spouse out of the household for the last
        # six months.
        # Keep the existing ordinary-age proxy for the narrower 152(f)(1)
        # relationship required by 7703(b), even when disability waives age.
        resident_child = (
            is_qualifying_child
            & person("is_qualifying_child_dependent", period)
            & lived_with_filer
        )
        treated_unmarried_qualifies = tax_unit.sum(resident_child) > 0
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        surviving_spouse = tax_unit("surviving_spouse_eligible", period)
        unmarried_qualifies = has_qualifying_person & ~married & ~is_separated
        # ~married masks the JOINT-with-is_separated=true case: a JOINT
        # filer cannot use IRC 7703(b)(1) because they have not filed a
        # separate return. MFS filers (spouse in a different tax unit) have
        # married=false and continue to qualify via this branch.
        separated_qualifies = (
            treated_unmarried_qualifies & is_separated & ~married & lived_apart
        )
        return (unmarried_qualifies | separated_qualifies) & ~surviving_spouse
