from policyengine_us.model_api import *


class la_general_relief_spouse_case(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Two-person spouse case for Los Angeles County General Relief"
    definition_period = MONTH
    defined_for = "in_la"
    # GR 44-203, Household Composition and Living Arrangement
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/emergency-aid/household-composition-and-living-arrangement.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person(
            "la_general_relief_immigration_status_eligible_person", period
        )
        spm_unit_id = spm_unit.members_entity_id
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id

        def has_two_eligible_members_here(group):
            # Both eligible members must also live in the same SPM unit.
            return (group.sum(eligible) == 2) & (
                group.max(where(eligible, spm_unit_id, -np.inf))
                == group.min(where(eligible, spm_unit_id, np.inf))
            )

        # Only a tax unit's head and spouse can be eligible, so two eligible
        # members are the couple. Another adult in the home, such as an adult
        # child who files alone, heads a different tax unit.
        married_family = person.family("is_married", period)
        spouses_on_one_return = married_family & has_two_eligible_members_here(
            person.tax_unit
        )
        # Spouses who file separately each head their own tax unit, so no one
        # has the spouse role. Their marital unit identifies them.
        marital_unit = person.marital_unit
        spouses_on_two_returns = (
            has_two_eligible_members_here(marital_unit)
            & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
            & ~marital_unit.any(person("is_separated", period))
        )
        # A caller can say a family is married without grouping the spouses.
        # They are the couple when it has no other tax unit head or spouse.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        only_couple_in_family = (
            married_family
            & (person.family.sum(head_or_spouse) == 2)
            & has_two_eligible_members_here(person.family)
        )
        return spm_unit.any(
            spouses_on_one_return | spouses_on_two_returns | only_couple_in_family
        )
