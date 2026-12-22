from policyengine_us.model_api import *


class shares_childcare_bill(Variable):
    value_type = bool
    entity = Person
    label = "Takes a share of the SPM unit's child care bill"
    definition_period = YEAR
    documentation = (
        "Whether pre_subsidy_childcare_expenses gives this person an equal "
        "share of spm_unit_pre_subsidy_childcare_expenses. Children under 18 "
        "share the bill. In a unit with no one under 18, the bill belongs to "
        "the members whom federal rules let a state's child care subsidy "
        "cover up to their 19th birthday: those who cannot care for themselves "
        "or are under court supervision, and who live with a parent or someone "
        "acting as one. The model takes anyone aged 19 or older in the unit as "
        "that parent, other than the person's spouse. An older brother or "
        "sister counts, since 45 CFR 98.2 includes anyone standing in for a "
        "parent. State programs read different inputs for those who cannot "
        "care for themselves, so is_disabled, is_incapable_of_self_care and "
        "has_developmental_delay each count. "
        "This says whose care the bill pays for, not which program covers "
        "that person. It doesn't read entered charges: a formula that splits "
        "a bill itself must also leave out anyone with an entered charge, "
        "including 0 for free care."
    )
    reference = "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(1)(ii)"

    def formula(person, period, parameters):
        return person("is_child", period)

    # The law behind this rule took effect on November 5, 1990 (see
    # older_child_age_limit), so 1991 is the first full year to apply it.
    def formula_1991(person, period, parameters):
        age_limit = parameters(period).gov.hhs.ccdf.older_child_age_limit
        spm_unit = person.spm_unit
        age = person("age", period)
        is_child = person("is_child", period)
        # When only some people supply is_child, Core gives the others False,
        # so a unit with someone under 18 can have no one marked a child.
        unit_has_minor = spm_unit.any(is_child | (age < 18))
        needs_care = (
            person("is_disabled", period)
            | person("is_incapable_of_self_care", period)
            | person("has_developmental_delay", period)
            | person("is_under_court_supervision", period)
        )
        # 98.20(a)(3): the child lives with a parent, which 98.2 defines to
        # include a guardian or someone else acting as one. A spouse isn't
        # one. An older child is under the age limit, so anyone at or over it
        # in their two-person marital unit is their spouse.
        marital_unit = person.marital_unit
        spm_unit_id = spm_unit.reference_entity.members_entity_id
        is_couple_in_unit = (marital_unit.nb_persons() == 2) & (
            marital_unit.min(spm_unit_id) == marital_unit.max(spm_unit_id)
        )
        is_adult = age >= age_limit
        adult_spouses = where(is_couple_in_unit, marital_unit.sum(is_adult), 0)
        # Spouses who file separately can each have a marital unit of their own.
        # So when only two people aged 18 or older live in the unit, in different
        # tax units, the other one is also a spouse if both tax units report
        # cohabiting spouses, or if the two are the only adults of a married
        # family.
        is_grown = age >= 18
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id
        in_one_of_their_tax_units = tax_unit_id == spm_unit.max(
            where(is_grown, tax_unit_id, -1)
        )
        two_filers = (spm_unit.sum(is_grown) == 2) & (
            spm_unit.sum(is_grown & in_one_of_their_tax_units) == 1
        )
        family = person.family
        in_married_pair = family("is_married", period) & (family.sum(is_grown) == 2)
        in_cohabiting_unit = person.tax_unit("cohabitating_spouses", period)
        is_couple_filing_apart = two_filers & (
            (spm_unit.sum(is_grown & in_married_pair) == 2)
            | (spm_unit.sum(is_grown & in_cohabiting_unit) == 2)
        )
        has_caretaker = (
            spm_unit.sum(is_adult) > adult_spouses
        ) & ~is_couple_filing_apart
        older_child = (age < age_limit) & needs_care & has_caretaker
        return where(unit_has_minor, is_child, older_child)
