from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    is_enrolled,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


def _annual_dollars(amount):
    # Recover cents only when they round-trip to the reported float32 value.
    dollars = amount.astype(np.float64)
    cents = np.round(dollars, 2)
    return where(cents.astype(np.float32) == dollars, cents, dollars)


class ks_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kansas CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm",
        "https://content.dcf.ks.gov/ees/KEESM/Robo07-21/Robo_07_01_21/keesm2835.htm",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7110.htm",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7122.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        eligibility = p.states.ks.dcf.ccap.eligibility
        person = spm_unit.members
        year = period.this_year
        caretaker = person("ks_ccap_is_caretaker", period)
        has_caretaker = spm_unit.sum(caretaker) > 0
        required_hours = eligibility.activity_hours
        # The model backdates new parameters. Keep the regular requirement
        # before the first supported study month.
        if period.start >= instant("2026-05-01"):
            required_hours = where(
                person("ks_ccap_study_plan_approved", period),
                eligibility.approved_study_hours,
                required_hours,
            )

        # Usual weekly hours describe weeks actually worked. When weeks are
        # unavailable, assume a business without wages covers the full year.
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        weeks_worked = person("weeks_worked", year)
        weeks = where(
            weeks_worked > 0, min_(weeks_worked, WEEKS_IN_YEAR), WEEKS_IN_YEAR
        )

        # Gross wages already include tips. Use pre-response earnings and
        # hours because labor supply responses can depend on CCAP.
        wages = person("employment_income_before_lsr", year).astype(np.float64)
        gross = person("ks_ccap_self_employment_gross_income", year)
        actual_cost = person("ks_ccap_self_employment_expenses", year)
        cost = max_(gross * eligibility.self_employment_expense_rate, actual_cost)
        # With only tax-net inputs, use positive earnings as a proxy. A
        # business loss cannot offset wages or another income source.
        net_sources = [
            person(source, year)
            for source in (
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
                "farm_operations_income",
            )
        ]
        tax_net_proxy = sum(max_(source, 0) for source in net_sources)
        business_earnings = where(gross >= 0, max_(gross - cost, 0), tax_net_proxy)

        # Compare total earnings. Allow one representable step at the
        # required-earnings threshold for the precision of the float32 inputs.
        required_earnings = weekly_hours.astype(np.float64) * weeks * p.dol.minimum_wage
        wage_floor = np.nextafter(required_earnings.astype(weekly_hours.dtype), -np.inf)
        meets_wage_floor = wages + business_earnings >= wage_floor
        approved = person("ks_ccap_new_self_employment_approved", period)

        # A wage job can qualify independently alongside a business with
        # no positive net income. Keep total hours for the combined test.
        job_hours = person("ks_ccap_job_hours", year).astype(np.float64)
        loss = np.logical_or.reduce([source < 0 for source in net_sources])
        business_without_profit = where(
            gross >= 0,
            _annual_dollars(gross) <= _annual_dollars(actual_cost),
            loss & (tax_net_proxy == 0),
        )
        job_qualifies = (
            (weeks_worked > 0)
            & (wages > 0)
            & business_without_profit
            & (job_hours >= required_hours)
            & (job_hours <= weekly_hours)
            & (_annual_dollars(wages) >= job_hours * weeks * p.dol.minimum_wage)
        )

        # An employer must pay the minimum wage. With wages and no weeks
        # reported, lower pay points to work in part of the year, so test only
        # the hours.
        short_job = (weeks_worked <= 0) & (wages > 0)

        # KEESM 4410 leaves relatives such as a grown child off the case. Test
        # only the hours of a filer whose return holds no eligible child and
        # whom no eligible child in the unit names as a parent.
        child = person("ks_ccap_eligible_child", period)
        named_parent = is_parent_of_child_in_spm_unit(
            person, year, child & has_parent_ids(person, year)
        )
        filer = person("is_tax_unit_head_or_spouse", year)
        other_filer = filer & ~person.tax_unit.any(child) & ~named_parent

        # Don't test a dependent parent who reports earnings but no hours.
        no_hours = (weekly_hours <= 0) & (wages + business_earnings > 0)
        tested = caretaker & (filer | ~no_hours)

        working = (weekly_hours >= required_hours) & (
            meets_wage_floor | approved | short_job | other_filer | job_qualifies
        )

        # KEESM 2835 asks no hours or earnings of a teen parent completing
        # high school. Infer parenthood on the return only for unlinked children.
        pupil = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        parent = is_parent_of_child_in_spm_unit(person, year, child) | (
            filer & person.tax_unit.any(child & ~has_parent_ids(person, year))
        )
        teen_parent = (
            (period.start >= instant("2021-07-01"))
            & parent
            & pupil
            & (each_age_in_month(person, period) < eligibility.teen_parent_age_limit)
        )

        # KEESM 2835(3) asks no 20 hours of an adult with a documented
        # condition. The care must still support a caretaker's employment, so
        # another caretaker of the child has to qualify.
        supported = person.spm_unit.any(tested & working & ~other_filer)
        capacity = person("ks_ccap_work_capacity", period)
        unable = where(
            capacity == capacity.possible_values.UNSTATED,
            person("is_disabled", year),
            capacity == capacity.possible_values.UNABLE,
        )
        excused = unable & supported
        no_ineligible_caretaker = (
            spm_unit.sum(tested & ~working & ~teen_parent & ~excused) == 0
        )
        return is_enrolled(spm_unit, period) | (has_caretaker & no_ineligible_caretaker)
