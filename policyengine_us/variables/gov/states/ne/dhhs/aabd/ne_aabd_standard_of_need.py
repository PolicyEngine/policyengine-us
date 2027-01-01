from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential import (
    independent_need,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._budget import cents


class ne_aabd_standard_of_need(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=9",
        # 469 NAC 3-006.02B2b and 3-006.02B3a(1), PDF pages 129-130
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20469%20-%20Assistance%20to%20the%20Aged%2C%20Blind%2C%20Disabled%20Program.pdf#page=3",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period, parameters):
        return annual_need_cents(person, period, parameters) / (100 * MONTHS_IN_YEAR)


def annual_need_cents(person, period, parameters):
    """Before the income test, so eligibility and payment use the same need."""
    p = parameters(period).gov.states.ne.dhhs.aabd
    living_arrangement = person("ne_aabd_living_arrangement", period)
    LA = living_arrangement.possible_values
    is_independent = living_arrangement == LA.INDEPENDENT
    couple_applies = person("ne_aabd_couple_rate_applies", period)
    independent_total = independent_need(person, period, p)
    # Couples split the combined budget 50/50 between spouses.
    independent_amount = where(
        couple_applies,
        independent_total / 2,
        independent_total,
    )
    # Outside long-term care, each standard is a fixed amount above federal SSI.
    fbr = parameters(period).gov.ssa.ssi.amount.individual
    standard = 100 * select(
        [living_arrangement == LA.LONG_TERM_CARE, living_arrangement == LA.NONE],
        [p.long_term_care_standard, 0],
        default=fbr + p.alternate_living_fbr_offset[living_arrangement],
    )
    # The board and room standard is a maximum that includes personal needs.
    # Use it in full unless the person reports what they pay.
    charge = person("ne_aabd_board_and_room_charge", period)
    alternate_amount = where(
        (living_arrangement == LA.BOARD_AND_ROOM) & (charge > 0),
        min_(cents(charge) + p.board_and_room_personal_needs * 100, standard),
        standard,
    )
    alternate_amount = where(
        couple_applies & (living_arrangement == LA.BOARD_AND_ROOM),
        _ssi_couple_total(person, period.this_year, alternate_amount) / 2,
        alternate_amount,
    )
    return where(is_independent, independent_amount, alternate_amount * MONTHS_IN_YEAR)
