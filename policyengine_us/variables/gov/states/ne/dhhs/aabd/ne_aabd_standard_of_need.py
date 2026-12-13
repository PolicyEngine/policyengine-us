from policyengine_us.model_api import *


class ne_aabd_standard_of_need(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        # 469 NAC 3-006.02B2b and 3-006.02B3a(1), PDF pages 129-130
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20469%20-%20Assistance%20to%20the%20Aged%2C%20Blind%2C%20Disabled%20Program.pdf#page=3",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.aabd
        living_arrangement = person("ne_aabd_living_arrangement", period)
        LA = living_arrangement.possible_values
        is_independent = living_arrangement == LA.INDEPENDENT
        couple_applies = person("ne_aabd_couple_rate_applies", period)
        # Per 469 NAC 3-006.02B1a / 3-006.02B3a(1)(a), the independent
        # budget is the standard of need plus actual shelter expense up to
        # the single (one person) or multiple (couple) shelter cap. Shelter
        # includes rent and home ownership expenses (469 NAC 3-004.02).
        independent_size = where(couple_applies, 2, 1)
        independent_son = p.standard_of_need.independent[independent_size]
        shelter_max = where(
            couple_applies,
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
        # The board and room maximum includes personal needs. Use the
        # resident's own rent for the fee, excluding other household costs.
        personal_needs = p.board_and_room_personal_needs
        # Medicaid-paid drug treatment allows only personal needs. SSI
        # identifies majority payment only, so conservatively exclude the
        # fee for treatment stays even when the federal rate is unreduced.
        in_treatment = person("ssi_lives_in_medical_treatment_facility", period)
        fee = where(in_treatment, 0, max_(person("rent", period), 0))
        alternate_amount = p.alternate_living_standard[living_arrangement]
        alternate_amount = where(
            living_arrangement == LA.BOARD_AND_ROOM,
            min_(fee + personal_needs, alternate_amount),
            alternate_amount,
        )
        return where(is_independent, independent_amount, alternate_amount)
