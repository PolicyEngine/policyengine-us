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
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7110.htm",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7122.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        eligibility = p.states.ks.dcf.ccap.eligibility
        person = spm_unit.members
        year = period.this_year
        caretaker = person("ks_ccap_is_caretaker", period)

        # Usual weekly hours describe weeks actually worked. When weeks are
        # unavailable, assume earnings cover the full year.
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
        tax_net_proxy = (
            max_(person("self_employment_income_before_lsr", year), 0)
            + max_(person("sstb_self_employment_income_before_lsr", year), 0)
            + max_(person("farm_operations_income", year), 0)
        )
        business_earnings = where(gross >= 0, max_(gross - cost, 0), tax_net_proxy)

        # Compare total earnings. Allow one representable step at the
        # required-earnings threshold for the precision of the float32 inputs.
        required_earnings = weekly_hours.astype(np.float64) * weeks * p.dol.minimum_wage
        wage_floor = np.nextafter(required_earnings.astype(weekly_hours.dtype), -np.inf)
        meets_wage_floor = wages + business_earnings >= wage_floor
        approved = person("ks_ccap_new_self_employment_approved", period)
        individually_eligible = (weekly_hours >= eligibility.activity_hours) & (
            meets_wage_floor | approved
        )

        has_caretaker = spm_unit.sum(caretaker) > 0
        no_ineligible_caretaker = spm_unit.sum(caretaker & ~individually_eligible) == 0
        return spm_unit("is_tanf_enrolled", period) | (
            has_caretaker & no_ineligible_caretaker
        )
