from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi


class hi_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/hawaii/Haw-Code-R-SS-17-676-54-1",
        "https://www.law.cornell.edu/regulations/hawaii/Haw-Code-R-SS-17-676-2",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=20",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        tanf = parameters(period).gov.states.hi.dhs.tanf
        p = tanf.deductions.dependent_care

        # Per HAR 17-676-54.1(c)(4) and (d)(4) and the HAR 17-676-2
        # definition, the deduction covers only the cost of care for each
        # incapacitated adult in the household (State Plan 10.2.2: "cost of
        # care for a disabled adult household member"). Child care is not
        # deducted.
        person = spm_unit.members
        is_adult = ~person("is_child", period.this_year)
        is_disabled_adult = is_adult & person("is_disabled", period.this_year)
        # An SSI recipient's care doesn't count: that adult isn't assisted here.
        eligible_care = is_disabled_adult & ~receives_ssi(person, period)
        annual = where(
            has_entry(person, "care_expenses", period),
            person("care_expenses", period.this_year),
            person("pre_subsidy_care_expenses", period.this_year),
        ).astype(np.float64)
        adult_care_expenses = np.floor(np.rint(annual * 100) / 1_200) * eligible_care

        # Keep the adult-hours estimate when the applicant is unknown.
        claimant = is_adult & person("hi_tanf_care_claimant", period)
        identified = spm_unit.sum(claimant) == 1
        worker = where(spm_unit.project(identified), claimant, is_adult)
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        # HAR 17-676-2 permits either the weekly or monthly hours test.
        weekly = spm_unit.max(where(worker, hours, 0))
        if len(p.amount.thresholds):
            monthly = person("hi_tanf_monthly_hours_worked", period)
            full_month = spm_unit.any(
                claimant & (monthly >= tanf.eligibility.full_time_monthly_hours)
            )
            weekly = where(
                identified & full_month, tanf.eligibility.full_time_weekly_hours, weekly
            )
        rate = p.amount.calc(weekly)

        # Deduct each disabled adult's actual cost up to the rate
        return spm_unit.sum(min_(adult_care_expenses, spm_unit.project(rate)))
