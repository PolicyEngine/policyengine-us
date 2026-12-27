from policyengine_us.model_api import *


class id_iccp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Idaho Child Care Program benefit amount"
    defined_for = "id_iccp_eligible"
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=15",
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160612.pdf#page=15",
    )

    def formula(spm_unit, period, parameters):
        maximum_monthly_benefit = add(
            spm_unit, period, ["id_iccp_maximum_monthly_benefit"]
        )
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_benefit)
        return max_(capped_expenses - spm_unit("id_iccp_copay", period), 0)

    def formula_2021_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("id_iccp_eligible_child", period)
        annual_bill = person("pre_subsidy_childcare_expenses", year)

        # Core fills omitted person inputs with -0.0. A reported zero
        # (free care) or a negative credit still itemizes this unit's bill.
        has_input = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        )
        omitted = (annual_bill == 0) & np.signbit(annual_bill)
        itemized = spm_unit.any(has_input & ~omitted)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        pooled = (unit_bill > 0) & ~itemized

        if pooled.any():
            # Allocate a pooled bill among attendees before checking payment eligibility.
            p = parameters(period).gov.states.id.dhw.iccp.age_threshold
            needs_supervision = person("is_disabled", year) | person(
                "is_under_court_supervision", year
            )
            extended_age = needs_supervision & (person("age", year) < p.disabled_child)
            can_attend = person("is_child", year) | eligible_child | extended_age
            attends = can_attend & (person("childcare_hours_per_week", year) > 0)
            # With no recorded attendance, restore the standard split even
            # when another unit's input suppressed the person-level estimate.
            shares = where(
                spm_unit.project(spm_unit.any(attends)),
                attends,
                person("shares_childcare_bill", year),
            )
            share = unit_bill / max_(spm_unit.sum(shares), 1)
            annual_bill = where(
                spm_unit.project(pooled), spm_unit.project(share) * shares, annual_bill
            )

        # An eligible child's charge can contribute up to their local market rate.
        rate = person("id_iccp_maximum_monthly_benefit", period)
        capped_bill = max_(min_(annual_bill / MONTHS_IN_YEAR, rate), 0)
        capped_expenses = spm_unit.sum(where(eligible_child, capped_bill, 0))
        return max_(capped_expenses - spm_unit("id_iccp_copay", period), 0)
