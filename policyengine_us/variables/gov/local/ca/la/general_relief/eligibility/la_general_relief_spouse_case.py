from datetime import date

from policyengine_us.model_api import *


# ABP 392, July 2021 schedule.
SCHEDULE_START = date(2021, 7, 1)
# First full year of the schedule.
CASES_START = date(2022, 1, 1)


def receives_other_cash_aid(person, month):
    # GR 44-203 and 44-101 exclude aid recipients and their income.
    aided = person("ssi", month) > 0
    if month.start.date < CASES_START:
        return aided
    # A positive individual calculation alone does not imply payment.
    paid = person.spm_unit("ca_capi", month.this_year) > 0
    return aided | (paid & (person("ca_capi_person", month) > 0))


def possible_partners(person, candidate, period):
    # GR 44-203. Compare only members of the same family, including
    # cross-slot parent IDs. Zero denotes a missing link.
    family = person.family
    own = person("person_id", period)
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    possible = np.zeros_like(candidate)
    for index in range(int(family.nb_persons().max(initial=0))):
        other = family.value_nth_person(index, candidate)
        other_id = family.value_nth_person(index, own)
        parent = (other_id != 0) & ((first == other_id) | (second == other_id))
        for ids in (first, second):
            link = family.value_nth_person(index, ids)
            parent |= (link != 0) & ((own == link) | (first == link) | (second == link))
        possible |= (
            other & ~parent & (family.reference_entity.members_position != index)
        )
    return candidate & possible


def spouse_members(spm_unit, period):
    person = spm_unit.members
    family = person.family
    marital = person.marital_unit
    tax = person.tax_unit
    home = spm_unit.members_entity_id
    returns = tax.reference_entity.members_entity_id
    married = family("is_married", period)
    separated = person("is_separated", period) | marital(
        "marital_unit_lived_apart", period.this_year
    )
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    adult = head | spouse
    eligible = person(
        "la_general_relief_immigration_status_eligible_person", period
    ) & ~receives_other_cash_aid(person, period)

    def together(group, members):
        return group.max(where(members, home, -np.inf)) == group.min(
            where(members, home, np.inf)
        )

    # Identify the pair before checking SSI or immigration status. An
    # ineligible partner still prevents substitution of another relative.
    joint = (
        married
        & (tax.sum(adult) == 2)
        & together(tax, adult)
        & ~tax.any(adult & separated)
    )
    separate = (
        (marital.sum(adult) == 2)
        & together(marital, adult)
        & (marital.min(returns) != marital.max(returns))
        & ~marital.any(separated)
    )
    recorded = adult & (joint | separate)
    candidate = (
        head & ~separated & married & ~family.any(spouse | (marital.nb_persons() > 1))
    )
    possible = possible_partners(person, candidate, period.this_year)
    fallback = possible & together(family, possible)
    pair = recorded | fallback
    # With several possible pairs, retain the whole unit's attribution
    # and require every possible partner to qualify, as before.
    both = (
        (joint & (tax.sum(adult & eligible) == 2))
        | (separate & (marital.sum(adult & eligible) == 2))
        | (fallback & ~family.any(fallback & ~eligible))
    )
    identified = spm_unit.project(spm_unit.sum(pair) == 2)
    return spm_unit.any(pair & both), pair & identified, eligible


class la_general_relief_spouse_case(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Two-person spouse case for Los Angeles County General Relief"
    definition_period = MONTH
    defined_for = "in_la"
    # GR 44-203, Household Composition and Living Arrangement
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/emergency-aid/household-composition-and-living-arrangement.html"

    def formula_2021_07_01(spm_unit, period, parameters):
        return spouse_members(spm_unit, period)[0]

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
