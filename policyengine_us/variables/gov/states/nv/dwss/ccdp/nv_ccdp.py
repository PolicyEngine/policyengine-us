from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
    itemizes_childcare_charges,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.nv_ccdp_age_group import (
    NVCCDPAgeGroup,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.nv_ccdp_provider_type import (
    NVCCDPProviderType,
)
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    own_weekly_hours,
    shares_family_bill,
)


class nv_ccdp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Nevada CCDP benefit amount"
    definition_period = MONTH
    defined_for = "nv_ccdp_eligible"
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=29"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        expenses = person("pre_subsidy_childcare_expenses", period)
        eligible_child = person("nv_ccdp_eligible_child", period)
        daily_rate = person("nv_ccdp_provider_rate", period)
        return _reimbursement(
            spm_unit, period, parameters, expenses, eligible_child, daily_rate
        )

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        expenses = person("pre_subsidy_childcare_expenses", period)
        year = period.this_year
        # Core stops splitting pooled bills when any family enters charges.
        # Restore the split independently in each non-itemizing home.
        reported = reports_childcare_charge(person, year)
        itemized = itemizes_childcare_charges(spm_unit, year)
        eligible_child = nv_ccdp_child_in_month(person, period, parameters)
        attending = (
            (person("is_child", year) | eligible_child)
            & (own_weekly_hours(person, year) > 0)
            & ~reported
        )
        shares = where(
            person.spm_unit.any(attending),
            attending,
            shares_family_bill(person, year) & ~reported,
        )
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        share = bill / max_(spm_unit.sum(shares), 1) / MONTHS_IN_YEAR
        expenses = where(
            spm_unit.project(itemized), expenses, spm_unit.project(share) * shares
        )

        qualified = person("nv_ccdp_qualified_child", period)
        placed = person("nv_ccdp_protective_care_group", period) > 0
        daily_rate = _monthly_age_rate(person, period, parameters, qualified)
        return _reimbursement(
            spm_unit, period, parameters, expenses, qualified, daily_rate, placed
        )


def _monthly_age_rate(person, period, parameters, payable_child):
    daily_rate = person("nv_ccdp_provider_rate", period)
    # The standalone rate is gated by annual age. Recompute the rate for
    # monthly age changes and for certified children past the annual cutoff.
    age = person("age_in_month", period)
    changed = payable_child & (
        (age != person("age", period.this_year))
        | ~person("nv_ccdp_eligible_child", period)
    )
    if np.any(changed):
        ccdp = parameters(period).gov.states.nv.dwss.ccdp
        age_group = NVCCDPAgeGroup.encode(
            ccdp.age_group.months.calc(age * MONTHS_IN_YEAR).astype(int)
        )
        region = person("nv_ccdp_region", period)
        star = person("nv_ccdp_provider_star_rating", period)
        fcc = person("nv_ccdp_provider_type", period) == NVCCDPProviderType.FCC
        rate = where(
            fcc,
            ccdp.rates.fcc[region][age_group][star],
            ccdp.rates.center[region][age_group][star],
        )
        daily_rate = where(changed, rate, daily_rate)
    return daily_rate


def _reimbursement(
    spm_unit, period, parameters, expenses, payable_child, daily_rate, placed=False
):
    # MS 163: cap each charge before subtracting the traditional copay.
    p = parameters(period).gov.states.nv.dwss.ccdp.billing
    monthly_max_rate = daily_rate * p.monthly_billed_days
    per_child_reimbursement = min_(expenses, monthly_max_rate) * payable_child
    ordinary = spm_unit.sum(per_child_reimbursement * np.logical_not(placed))
    placement = spm_unit.sum(per_child_reimbursement * placed)
    copay = spm_unit("nv_ccdp_copay", period)
    return max_(ordinary - copay, 0) + placement
