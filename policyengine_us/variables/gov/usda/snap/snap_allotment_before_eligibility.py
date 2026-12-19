from policyengine_us.model_api import *


class snap_allotment_before_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP allotment before eligibility screening"
    documentation = (
        "Calculated SNAP allotment, including the minimum for one- and two-person "
        "units and the Maryland, DC and New Jersey minimums, before eligibility "
        "screening. "
        "This allows zero-allotment participation rules to use the benefit "
        "calculation without a cycle."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.10#e_2_ii",
        "https://www.govinfo.gov/content/pkg/CFR-2017-title7-vol4/pdf/CFR-2017-title7-vol4-sec273-10.pdf#page=8",
        "https://www.govinfo.gov/content/pkg/FR-2017-01-06/pdf/2016-30663.pdf#page=30",
        # 7 CFR 273.10(e)(2)(iii): outside the initial month, a household of three
        # or more entitled to no benefits is denied, or certified with its
        # participation suspended.
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-10.pdf#page=8",
        # Md. Code, Hum. Servs. 5-501(d): Maryland raises the federally funded
        # benefit of a household with an older member to its minimum.
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-501&enactments=false",
        # HB 456 (2022) fiscal note: Maryland last paid its supplement for March
        # 2020, to 25,099 recipients.
        "https://mgaleg.maryland.gov/2022RS/fnotes/bil_0006/hb0456.pdf#page=2",
        # SB 35 (2024) fiscal note: emergency allotments "effectively suspended"
        # Maryland's supplement from April 2020 through February 2023.
        "https://mgaleg.maryland.gov/2024RS/fnotes/bil_0005/sb0035.pdf#page=2",
        # D.C. Code 4-261.04(a): the District raises a participating
        # household's federal benefit to $30.
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-261.04",
        # N.J.S.A. 44:10-111, as amended by P.L.2023, c.13: New Jersey raises a
        # federal benefit of at least $1 to $95.
        "https://pub.njleg.state.nj.us/Bills/2022/PL23/13_.HTM",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        expected_contribution = spm_unit("snap_expected_contribution", period)
        max_allotment = spm_unit("snap_max_allotment", period)
        min_allotment = spm_unit("snap_min_allotment", period)
        allotment = max_(min_allotment, max_allotment - expected_contribution)

        # Maryland, DC and New Jersey raise a federal benefit below their
        # minimum to that minimum. Maryland's law covers a household that
        # "receives a federally funded benefit" and New Jersey's a federal
        # benefit of at least $1, and a household of three or more with no
        # federal benefit is generally denied or suspended, so none tops up a
        # $0 benefit. Benefits are paid in whole dollars, so less than $1, which
        # a reform's maximum allotment with cents can leave, is no benefit
        # either.
        state_code = spm_unit.household("state_code_str", period)
        gets_federal_benefit = allotment >= 1
        p_md = parameters(period).gov.states.md.usda.snap.min_allotment
        # While emergency allotments brought every participating household to
        # the maximum allotment, no federally funded benefit in Maryland was
        # under its minimum, and Maryland paid no supplement from April 2020.
        # The emergency allotment is then the maximum minus the federal
        # benefit alone. Maryland paid the supplement for March 2020, the first
        # emergency-allotment month.
        p_ea = parameters(period).gov.usda.snap.emergency_allotment
        md_ea_in_effect = bool(p_ea.allowed) and bool(p_ea.in_effect.MD)
        md_suspended = md_ea_in_effect and bool(
            p_md.suspended_with_emergency_allotments
        )
        md_supplement_paid = bool(p_md.in_effect) and not md_suspended
        md_top_up = (
            md_supplement_paid
            & (state_code == "MD")
            & spm_unit("md_snap_elderly_present", period)
            & gets_federal_benefit
        )
        allotment = where(md_top_up, max_(allotment, p_md.amount), allotment)
        p_dc = parameters(period).gov.states.dc.dhs.snap.min_allotment
        dc_top_up = p_dc.in_effect & (state_code == "DC") & gets_federal_benefit
        allotment = where(dc_top_up, max_(allotment, p_dc.amount), allotment)
        p_nj = parameters(period).gov.states.nj.snap
        nj_top_up = p_nj.in_effect & (state_code == "NJ") & gets_federal_benefit
        allotment = where(nj_top_up, max_(allotment, p_nj.amount), allotment)

        p = parameters(period).gov.usda.snap
        larger_unit = (
            spm_unit("snap_unit_size", period) > p.min_allotment.maximum_household_size
        )
        uplift = larger_unit & np.isin(allotment, p.low_allotment_uplift)
        return allotment + uplift
