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
        # An SSI recipient cannot be the second GR recipient under GR 44-203.
        eligible = person(
            "la_general_relief_immigration_status_eligible_person", period
        ) & (person("ssi", period) <= 0)
        spm_unit_id = spm_unit.members_entity_id
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id

        def eligible_members_share_spm_unit(group, members=eligible):
            return group.max(where(members, spm_unit_id, -np.inf)) == group.min(
                where(members, spm_unit_id, np.inf)
            )

        def has_eligible_couple(group):
            return (group.sum(eligible) == 2) & eligible_members_share_spm_unit(group)

        # Only a tax unit's head and spouse can be eligible, so the model
        # treats two eligible members as the couple. Another adult in the home,
        # such as an adult child who files alone, heads a different tax unit.
        married_family = person.family("is_married", period)
        spouses_on_one_return = married_family & has_eligible_couple(person.tax_unit)
        # Spouses who file separately each head their own tax unit, so no one
        # has the spouse role. Their marital unit identifies them.
        marital_unit = person.marital_unit
        lived_apart = marital_unit("marital_unit_lived_apart", period.this_year)
        separated = person("is_separated", period) | lived_apart
        spouses_on_two_returns = (
            has_eligible_couple(marital_unit)
            & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
            & ~marital_unit.any(separated)
        )
        # A caller can say a family is married without grouping the spouses.
        # Only nonseparated heads can be spouses. This fallback does not apply
        # when someone has the spouse role, since their partner may live elsewhere.
        family = person.family
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        candidate = head & ~separated
        whole_family_eligible = (
            married_family
            & (family.sum(candidate) >= 2)
            & ~family.any(candidate & ~eligible)
            & ~family.any(spouse)
            & eligible_members_share_spm_unit(family, candidate)
        )
        # Read each couple only in the SPM unit where they live. Relatives in
        # the same tax unit or family can live elsewhere.
        return spm_unit.any(
            eligible
            & (
                spouses_on_one_return
                | spouses_on_two_returns
                | (candidate & whole_family_eligible)
            )
        )
