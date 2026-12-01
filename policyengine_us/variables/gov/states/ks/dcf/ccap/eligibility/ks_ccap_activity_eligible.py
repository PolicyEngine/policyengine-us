from policyengine_us.model_api import *


class ks_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kansas CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm",
    )

    def formula(spm_unit, period, parameters):
        # KEESM 2820 and 2835(3) set the hours and earnings requirements for
        # ordinary employment, including net self-employment income.
        p = parameters(period).gov
        minimum_hours = p.states.ks.dcf.ccap.eligibility.activity_hours
        person = spm_unit.members
        year = period.this_year
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        # Use hours and earnings before labor supply responses to avoid a cycle.
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        annual_hours = weekly_hours * WEEKS_IN_YEAR
        annual_earnings = add(
            person,
            year,
            [
                "employment_income_before_lsr",
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
                "farm_operations_income",
            ],
        )
        hourly_earnings = np.divide(
            annual_earnings,
            annual_hours,
            out=np.zeros_like(annual_earnings),
            where=annual_hours > 0,
        )
        individually_eligible = (weekly_hours >= minimum_hours) & (
            hourly_earnings >= p.dol.minimum_wage
        )
        has_caretaker = spm_unit.sum(is_head_or_spouse) > 0
        no_ineligible_caretaker = (
            spm_unit.sum(is_head_or_spouse & ~individually_eligible) == 0
        )
        non_tanf_eligible = has_caretaker & no_ineligible_caretaker
        # KEESM 2820 provides a separate TANF work-program route.
        is_tanf = spm_unit("is_tanf_enrolled", period)
        return is_tanf | non_tanf_eligible
