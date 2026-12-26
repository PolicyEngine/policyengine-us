from policyengine_us.model_api import *


class la_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP activity eligible"
    reference = "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=22"
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        gov = parameters(period).gov
        p = gov.states.la.ldoe.ccap
        person = spm_unit.members
        year = period.this_year
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        student = person("is_full_time_student", year)
        disabled = person("is_disabled", year)
        # LAC 28:CLXV.509.A.5.d reduces the hours requirement for households
        # that qualify for special needs child care (§103).
        has_special_needs_child = (
            add(spm_unit, period, ["la_ccap_special_needs_child"]) > 0
        )
        required_hours = where(
            has_special_needs_child,
            p.activity.special_needs_weekly_hours,
            p.activity.weekly_hours,
        )
        # LAC 28:CLXV.509.A.5.a: 20 hours per week of employment, training, or
        # education, or full-time student status; waived for disabled adults
        # (§509.A.5.a) — each adult must meet the requirement per the TEMP
        # definition in §103. The 90-day job-search waiver is a time-limited
        # certification state we don't model.
        # LAC 28:CLXV.509.A.5.a.i counts work hours paid at or above the
        # federal minimum hourly wage.
        verified_hours = person("la_ccap_minimum_wage_weekly_hours", period)
        # Annual totals can only estimate a single rate across all hours.
        hours = person("weekly_hours_worked", year)
        weeks = person("weeks_worked", year)
        weeks = where(weeks > 0, weeks, WEEKS_IN_YEAR)
        wages = add(person, year, p.income.wage_sources)
        self_employment_sources = p.income.self_employment_sources + [
            "sstb_self_employment_income",
            "partnership_self_employment_net_earnings",
        ]
        # The income list may already include either active business source.
        unique_sources = list(dict.fromkeys(self_employment_sources))
        self_employment = max_(add(person, year, unique_sources), 0)
        annual_earnings = wages.astype(float) + self_employment
        minimum_annual_earnings = hours.astype(float) * weeks * gov.dol.minimum_wage
        # Rounding each amount separately can put equal pay on opposite
        # sides of a half-cent boundary after a labor supply adjustment.
        meets_wage_floor = np.round(annual_earnings - minimum_annual_earnings, 2) >= 0
        estimated_hours = where(meets_wage_floor, hours, 0)
        countable_hours = where(verified_hours >= 0, verified_hours, estimated_hours)
        meets_work_requirement = countable_hours >= spm_unit.project(required_hours)
        meets = meets_work_requirement | student | disabled
        failing_adults = spm_unit.sum(is_head_or_spouse & ~meets)
        # §509.A.5.b waives the requirement for homeless parents.
        homeless = spm_unit.household("is_homeless", year)
        return (failing_adults == 0) | homeless
