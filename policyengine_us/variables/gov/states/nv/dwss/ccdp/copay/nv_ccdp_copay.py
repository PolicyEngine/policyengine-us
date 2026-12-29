from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility._nv_ccdp_income import (
    nv_ccdp_monthly_income,
    nv_ccdp_ordinary_annual_income,
)


class nv_ccdp_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Nevada CCDP monthly family co-payment"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/CC_PT_06-25_ANNUAL_INCOME_CHANGES_10.02.2025.pdf#page=1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.ccdp.copay
        annual_income = nv_ccdp_ordinary_annual_income(spm_unit, period, parameters)
        monthly_smi = spm_unit("nv_ccdp_smi", period)
        if period.start >= instant("2025-10-01"):
            # The chart includes the rounded upper dollar of each lower band.
            income = nv_ccdp_monthly_income(annual_income)
            copay = np.full_like(income, p.amount.amounts[0])
            for threshold, amount in zip(p.amount.thresholds[1:], p.amount.amounts[1:]):
                upper_dollar = np.floor(monthly_smi * threshold + 0.5)
                copay = where(income > upper_dollar, amount, copay)
        else:
            income = max_(annual_income, 0) / MONTHS_IN_YEAR
            copay = p.amount.calc(income / max_(monthly_smi, 1))
        # Manual MS 180/181 (Co-Payments) waives the copay for exactly three
        # categories: TANF/NEON referrals, CPS/foster placements, and homeless
        # households (plus a discretionary case-by-case waiver by the CCDP
        # Chief). Use is_tanf_enrolled for the NEON waiver to avoid the
        # CCDP <-> TANF circular dependency.
        # State Plan Section 3.3.1 also checks boxes to waive copays for families
        # with children with disabilities and for Head Start / Early Head Start,
        # but those are "broad flexibility" plan options the operative Manual
        # MS 180/181 does not adopt as automatic exemptions (and the State Plan's
        # Head Start waiver is specifically for wraparound-collaboration cases,
        # not all enrollees). We follow the operative Manual list and do not
        # model the disability or Head Start waivers at the moment.
        is_tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        if period.start >= instant("2024-07-01"):
            is_eligible_child = nv_ccdp_child_in_month(person, period, parameters)
            placed = person("nv_ccdp_protective_care_group", period) > 0
            # Keep the existing protective-services copay waiver when both
            # IDs are unknown, without excluding the family's income.
            year = period.this_year
            protected_without_ids = (
                person("receives_or_needs_protective_services", year)
                & (person("parent_1_id", year) == 0)
                & (person("parent_2_id", year) == 0)
            )
            exempt = placed | protected_without_ids
            placement_only = spm_unit.any(is_eligible_child & exempt) & ~spm_unit.any(
                is_eligible_child & ~exempt
            )
        else:
            is_eligible_child = person("nv_ccdp_eligible_child", period)
            protective = person("is_in_foster_care", period) | person(
                "receives_or_needs_protective_services", period.this_year
            )
            placement_only = spm_unit.any(is_eligible_child & protective)
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        return where(is_tanf_enrolled | placement_only | is_homeless, 0, copay)
