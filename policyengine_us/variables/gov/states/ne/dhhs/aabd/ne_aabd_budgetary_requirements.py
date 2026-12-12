from policyengine_us.model_api import *


class ne_aabd_budgetary_requirements(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD budgetary requirements"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period, parameters, additional_person_amount=0):
        p = parameters(period).gov.states.ne.dhhs.aabd
        living_arrangement = person("ne_aabd_living_arrangement", period)
        LA = living_arrangement.possible_values
        is_independent = living_arrangement == LA.INDEPENDENT
        couple_applies = person("ne_aabd_couple_rate_applies", period)
        # 469 NAC 3-006.02B2a includes approved essential persons in the
        # client's independent budget. Eligible spouses use the couple budget.
        approved_count = person("ne_aabd_approved_essential_person_count", period)
        independent_size = where(couple_applies, 2, 1 + max_(0, approved_count))
        independent_son = (
            p.standard_of_need.independent[min_(independent_size, 10)]
            + max_(0, independent_size - 10) * additional_person_amount
        )
        # Independent budgets with multiple people use the multiple shelter cap.
        shelter_max = where(
            independent_size > 1,
            p.shelter_allowance.multiple,
            p.shelter_allowance.single,
        )
        actual_shelter = where(
            (approved_count > 0) & ~couple_applies,
            person("ne_aabd_essential_person_budget_shelter", period),
            person.spm_unit("housing_cost", period),
        )
        independent_shelter = min_(max_(0, actual_shelter), shelter_max)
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
        additional_person_amount = parameters(
            period
        ).gov.states.ne.dhhs.aabd.standard_of_need.additional_person
        return ne_aabd_budgetary_requirements.formula(
            person, period, parameters, additional_person_amount
        )
