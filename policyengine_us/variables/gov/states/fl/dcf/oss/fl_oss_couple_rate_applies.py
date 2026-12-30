from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_eligible_apart_from_means,
    _ssi_monthly_joint_claim,
)


class fl_oss_couple_rate_applies(Variable):
    value_type = bool
    entity = Person
    label = "Florida OSS couple rate applies"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20150910233745id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2200.pdf#page=42",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=42",
        "https://web.archive.org/web/20251030232040/https://www.myflfamilies.com/sites/default/files/2025-05/Appendix%20A-12%20-%20State%20Funded%20Programs%20Eligibility%20Standards.pdf",
    )

    def formula(person, period, parameters):
        # DCF 2240.0613 lets spouses in the same home choose two state
        # budgets. Use the reported household for co-residence. An election
        # by either spouse applies to both, leaving federal SSI unchanged.
        joint_claim = _ssi_monthly_joint_claim(person, period)
        election = person("fl_oss_elects_individual_budget", period)
        separate = _ssi_couple_total(person, period, election) > 0
        p = parameters(period).gov.states.fl.dcf.oss
        adult = person("age_in_month", period) >= p.min_age
        # Joint resources are tested after choosing the budget. Failing
        # that test alone cannot create an automatic individual election.
        technical = person("is_ssi_eligible", period) | (
            ~person("meets_ssi_resource_test", period)
            & _ssi_eligible_apart_from_means(person, period)
        )
        eligible_adult = adult & technical
        both_meet_criteria = (
            _ssi_couple_total(person, period.this_year, eligible_adult.astype(int)) == 2
        )
        living_arrangement = person("fl_oss_living_arrangement", period)
        in_facility = living_arrangement != living_arrangement.possible_values.NONE
        both_in_facility = (
            _ssi_couple_total(person, period.this_year, in_facility.astype(int)) == 2
        )
        program_track = person("fl_oss_program_track", period)
        TRACK = program_track.possible_values
        both_on_redesign = (
            _ssi_couple_total(
                person, period.this_year, (program_track == TRACK.REDESIGN).astype(int)
            )
            == 2
        )
        both_on_protected = (
            _ssi_couple_total(
                person, period.this_year, (program_track == TRACK.PROTECTED).astype(int)
            )
            == 2
        )
        both_on_same_track = both_on_redesign | both_on_protected
        return (
            joint_claim
            & ~separate
            & both_meet_criteria
            & both_in_facility
            & both_on_same_track
        )
