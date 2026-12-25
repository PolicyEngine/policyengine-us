from policyengine_us.model_api import *


class ne_aabd_standard_of_need(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=9",
        # 469 NAC 3-006.02B2b and 3-006.02B3a(1), PDF pages 129-130
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20469%20-%20Assistance%20to%20the%20Aged%2C%20Blind%2C%20Disabled%20Program.pdf#page=3",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period, parameters):
        return where(
            person("ne_aabd_eligible", period),
            ne_aabd_standard_of_need.formula_2022_06_06(person, period, parameters),
            0,
        )

    def formula_2022_06_06(person, period, parameters):
        # The standard is part of the state income test.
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
        # The board and room standard is a maximum that includes personal needs.
        # Use it in full unless the person reports what they pay.
        standard = p.alternate_living_standard[living_arrangement]
        charge = person("ne_aabd_board_and_room_charge", period)
        alternate_amount = where(
            (living_arrangement == LA.BOARD_AND_ROOM) & (charge > 0),
            min_(charge + p.board_and_room_personal_needs, standard),
            standard,
        )
        return where(is_independent, independent_amount, alternate_amount)
