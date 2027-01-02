from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_eligible import (
    _ne_aabd_meets_non_ssi_conditions,
    ssi_receipt,
)


def _ssi_couple_lives_independently(person, period):
    # Per 469 NAC 3-006.02B3a(1), an eligible AABD couple living
    # together independently uses a single combined budget split
    # 50/50. Per SSA 2011 PDF p.2 footnote a, alternate-living
    # couples are treated as two individuals -- so the couple
    # branch only fires when both spouses are in INDEPENDENT.
    # is_ssi_eligible is used (not ne_aabd_eligible) to avoid a
    # circular dependency on the benefit calculation.
    joint_claim = person("ssi_claim_is_joint", period.this_year)
    both_ssi_eligible = (
        _ssi_couple_total(
            person, period.this_year, person("is_ssi_eligible", period).astype(int)
        )
        == 2
    )
    living_arrangement = person("ne_aabd_living_arrangement", period)
    LA = living_arrangement.possible_values
    is_independent = living_arrangement == LA.INDEPENDENT
    both_independent = (
        _ssi_couple_total(person, period.this_year, is_independent.astype(int)) == 2
    )
    return joint_claim & both_ssi_eligible & both_independent


class ne_aabd_couple_rate_applies(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska AABD couple rate applies"
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=10",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=130",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=2",
    )

    def formula(person, period):
        return _ssi_couple_lives_independently(person, period)

    def formula_2021_01_01(person, period, parameters):
        year = period.this_year
        arrangement = person("ne_aabd_living_arrangement", period)
        independent = arrangement == arrangement.possible_values.INDEPENDENT
        unlicensed = (
            arrangement == arrangement.possible_values.BOARD_AND_ROOM
        ) & person("ne_aabd_unlicensed_board_and_room", period)
        shared = (_ssi_couple_total(person, year, independent) == 2) | (
            _ssi_couple_total(person, year, unlicensed) == 2
        )
        state_candidate = shared & _ne_aabd_meets_non_ssi_conditions(
            person, period, parameters
        )
        both_state_candidates = _ssi_couple_total(person, year, state_candidate) == 2

        # 469 NAC 3-004.02(B)(iv) combines eligible independent spouses.
        receives_ssi = ssi_receipt(person, period)
        either_receives_ssi = _ssi_couple_total(person, year, receives_ssi) > 0
        return where(
            either_receives_ssi,
            _ssi_couple_lives_independently(person, period)
            | (both_state_candidates & unlicensed & person("ssi_claim_is_joint", year)),
            both_state_candidates,
        )
