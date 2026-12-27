from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    housing_grant_only_in_other_months,
)


class snap_federal_allotment_before_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP federal allotment before eligibility screening"
    documentation = (
        "Calculated federal SNAP allotment, including the federal minimum for "
        "one- and two-person units, before any state supplement and before "
        "eligibility screening. For a Minnesota family on MFIP, the food part of "
        "its MFIP grant."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.10#e_2_ii",
        "https://www.govinfo.gov/content/pkg/CFR-2017-title7-vol4/pdf/CFR-2017-title7-vol4-sec273-10.pdf#page=8",
        "https://www.govinfo.gov/content/pkg/FR-2017-01-06/pdf/2016-30663.pdf#page=30",
        "https://www.revisor.mn.gov/statutes/cite/142G.26#stat.142G.26.3",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap
        expected_contribution = spm_unit("snap_expected_contribution", period)
        max_allotment = spm_unit("snap_max_allotment", period)
        min_allotment = spm_unit("snap_min_allotment", period)
        allotment = max_(min_allotment, max_allotment - expected_contribution)
        larger_unit = (
            spm_unit("snap_unit_size", period) > p.min_allotment.maximum_household_size
        )
        uplift = larger_unit & np.isin(allotment, p.low_allotment_uplift)
        allotment = allotment + uplift
        # Minn. Stat. 142G.26, subd. 3: nobody gets both SNAP and MFIP's food
        # portion for a month. A family with MFIP cash, the housing assistance
        # grant included, gets the food portion. One whose income leaves only
        # food from MFIP gets the larger of the two.
        mfip_food = spm_unit("mn_mfip_food_assistance", period)
        mfip_cash = add(
            spm_unit, period, ["mn_mfip", "mn_mfip_housing_assistance_grant"]
        )
        gets_mfip_cash = (mfip_food > 0) & (mfip_cash > 0)
        # The year's tanf amount can hold the housing assistance grant of other
        # months. SNAP counts the grant only in a month in which the family gets
        # it. If the family gets neither MFIP food nor the grant this month, SNAP
        # is exactly the amount without the grant, also where that is 0.
        no_grant = spm_unit("mn_mfip_housing_assistance_grant", period) == 0
        without_grant = no_grant * spm_unit(
            "mn_mfip_snap_without_housing_grant", period
        )
        allotment = where(
            housing_grant_only_in_other_months(spm_unit, period, parameters),
            without_grant,
            max_(allotment, without_grant),
        )
        return where(gets_mfip_cash, mfip_food, max_(allotment, mfip_food))
