from policyengine_us.model_api import *


class ne_aabd_standard_of_need(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period, parameters, essential_person_count=0):
        p = parameters(period).gov.states.ne.dhhs.aabd
        living_arrangement = person("ne_aabd_living_arrangement", period)
        LA = living_arrangement.possible_values
        is_independent = living_arrangement == LA.INDEPENDENT
        couple_applies = person("ne_aabd_couple_rate_applies", period)
        # 469 NAC 3-006.02B2a includes approved essential persons in the
        # client's independent budget. Eligible spouses use the couple budget.
        independent_size = where(couple_applies, 2, 1 + essential_person_count)
        independent_son = p.standard_of_need.independent[independent_size]
        # Independent budgets with multiple people use the multiple shelter cap.
        shelter_max = where(
            independent_size > 1,
            p.shelter_allowance.multiple,
            p.shelter_allowance.single,
        )
        actual_shelter = person.spm_unit("housing_cost", period)
        independent_shelter = min_(actual_shelter, shelter_max)
        independent_total = independent_son + independent_shelter
        # Couples split the combined budget 50/50 between spouses.
        independent_amount = where(
            couple_applies,
            independent_total / 2,
            independent_total,
        )
        # Alternate-living standards already include the $64 personal
        # needs allowance (except LONG_TERM_CARE, where Medicaid covers
        # personal needs and the standard is just $60). Per SSA 2011 PDF
        # p.2 footnote a, alternate-living couples are treated as two
        # individuals -- no pooling.
        alternate_amount = p.alternate_living_standard[living_arrangement]
        return where(is_independent, independent_amount, alternate_amount)

    def formula_2021(person, period, parameters):
        essential_person_count = person(
            "ne_aabd_approved_essential_person_count", period
        )
        # The rate table covers the client and up to nine essential persons.
        return ne_aabd_standard_of_need.formula(
            person, period, parameters, min_(max_(essential_person_count, 0), 9)
        )
