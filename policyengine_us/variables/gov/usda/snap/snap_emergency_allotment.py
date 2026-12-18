from policyengine_us.model_api import *


class snap_emergency_allotment(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "SNAP emergency allotment"
    label = "SNAP emergency allotment"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2017/#a",
        # Families First Coronavirus Response Act, section 2302(a)(1).
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=12",
        # FNS emergency allotment questions and answers (May 20, 2021),
        # questions 18 to 20.
        "https://web.archive.org/web/20251117084029/https://fns-prod.azureedge.us/sites/default/files/resource-files/EA%20QAs_5_20_2021_FINAL.pdf#page=5",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # Save time by only recalculating the EA parameters for each month,
        # rather than the whole parameter tree for each month.
        p = parameters.gov.usda.snap.emergency_allotment(period)
        if not p.allowed:
            return 0
        # Federal SNAP rules are defined in U.S.C Title 7, Chapter 51, which also
        # defines state powers to modify the rules.
        eligible = spm_unit("is_snap_eligible", period)
        max_allotment = spm_unit("snap_max_allotment", period)
        normal_allotment = spm_unit("snap_normal_allotment", period)
        # Emergency allotments go to households participating in SNAP (FFCRA
        # section 2302(a)(1)). FNS does not count a household that receives
        # zero benefits because its income is too high as participating, so it
        # gets no emergency allotment; a household receiving the minimum
        # allotment does. FNS's exception for a household prorated to zero in
        # its initial month does not arise, because the model does not prorate.
        participating = eligible & (normal_allotment > 0)
        # Calculate emergency allotment, which provides participating
        # households the maximum.
        state = spm_unit.household("state_code", period)
        ea_in_effect = p.in_effect[state]
        ea_minimum = p.minimum
        ea_amount_if_in_effect = max_(ea_minimum, max_allotment - normal_allotment)
        return participating * ea_in_effect * ea_amount_if_in_effect
