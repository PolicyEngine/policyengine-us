from policyengine_us.model_api import *


class snap_state_supplement(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP benefits paid from state money alone"
    documentation = (
        "Part of the SNAP benefit that Maryland, DC or New Jersey adds to the "
        "federal allotment from its own money: the top-up to the state's "
        "minimum and DC's temporary local benefit."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-501&enactments=false",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-261.04",
        "https://pub.njleg.state.nj.us/Bills/2022/PL23/13_.HTM",
        "https://code.dccouncil.gov/us/dc/council/laws/24-301",
    )

    def formula(spm_unit, period, parameters):
        state = spm_unit.household("state_code_str", period)
        pays_supplement = np.isin(state, ["DC", "MD", "NJ"])
        if not pays_supplement.any():
            return np.zeros(spm_unit.count)
        allotment = spm_unit("snap_allotment_before_eligibility", period)
        federal_allotment = spm_unit(
            "snap_federal_allotment_before_eligibility", period
        )
        # A benefit entered as an input counts as federal, all of it, unless it
        # equals the calculated one, as in snap_emergency_allotment.
        snap = spm_unit("snap", period)
        snap_is_calculated = snap == spm_unit("snap_if_takes_up", period)
        top_up_is_calculated = spm_unit("snap_normal_allotment", period) == allotment
        top_up = top_up_is_calculated * max_(allotment - federal_allotment, 0)
        local_benefit = spm_unit("dc_snap_temporary_local_benefit", period)
        # A household that gets no SNAP gets no supplement.
        supplement = snap_is_calculated * min_(top_up + local_benefit, snap)
        return pays_supplement * supplement
