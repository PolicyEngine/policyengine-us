from policyengine_us.model_api import *


class snap_min_allotment(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP minimum allotment"
    documentation = (
        "Federal minimum allotment for one- and two-person SNAP units, by region"
    )
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title7/pdf/USCODE-2024-title7-chap51-sec2017.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-10.pdf#page=8",
    )

    def formula(spm_unit, period, parameters):
        # Parameters for the minimum benefit.
        snap = parameters(period).gov.usda.snap
        min_allotment = snap.min_allotment
        snap_region = spm_unit.household("snap_region_str", period)

        # The federal minimum applies to one- and two-person SNAP units.
        size = spm_unit("snap_unit_size", period)
        eligible = (size > 0) & (size <= min_allotment.maximum_household_size)
        # The published adjustment reconciles the rounded maximum with the
        # minimum that USDA publishes under 7 U.S.C. 2017(a).
        relevant_max_allotment = snap.max_allotment.main[snap_region][
            str(min_allotment.relevant_max_allotment_household_size)
        ]
        federal_minimum = (
            np.round(min_allotment.rate * relevant_max_allotment)
            + min_allotment.published_adjustment[snap_region]
        )
        # Maryland, DC and New Jersey top up a federal benefit in
        # snap_allotment_before_eligibility.
        return eligible * federal_minimum
