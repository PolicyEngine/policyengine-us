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
        # questions 15 and 18 to 20. PDF pages 4-5.
        "https://web.archive.org/web/20251117084029/https://fns-prod.azureedge.us/sites/default/files/resource-files/EA%20QAs_5_20_2021_FINAL.pdf#page=4",
        # Md. Code, Hum. Servs. 5-501(d): Maryland's supplement for a household
        # with an older member and a federally funded benefit under its minimum.
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-501&enactments=false",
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
        # The test is on the federal benefit: FNS's question 15 excludes any
        # State-provided supplement from the base benefit, so Maryland's
        # minimum for a household with an older member does not make a zero
        # federal benefit count. One- and two-person households receive the
        # federal minimum; a larger household receives a federal benefit only
        # where its expected contribution is less than the maximum allotment.
        # Benefits are paid in whole dollars, so less than $1 is no benefit.
        p_min = parameters(period).gov.usda.snap.min_allotment
        size = spm_unit("snap_unit_size", period)
        federal_minimum_applies = (size > 0) & (size <= p_min.maximum_household_size)
        contribution = spm_unit("snap_expected_contribution", period)
        federal_benefit = federal_minimum_applies | (max_allotment - contribution >= 1)
        participating = eligible & (normal_allotment >= 1) & federal_benefit
        # Calculate emergency allotment, which provides participating
        # households the maximum. Subtracting the normal allotment, which
        # includes Maryland's supplement, keeps a Maryland household's total
        # at the maximum allotment: Md. Code, Hum. Servs. 5-501(d) pays the
        # supplement only where the federally funded benefit is less than the
        # state minimum, and with the emergency allotment it is not.
        state = spm_unit.household("state_code", period)
        ea_in_effect = p.in_effect[state]
        ea_minimum = p.minimum
        ea_amount_if_in_effect = max_(ea_minimum, max_allotment - normal_allotment)
        return participating * ea_in_effect * ea_amount_if_in_effect
