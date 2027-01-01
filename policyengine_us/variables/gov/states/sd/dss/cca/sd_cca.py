from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_income_eligible import (
    stored_cents,
)
from policyengine_us.variables.gov.states.sd.dss.cca.rates.sd_cca_provider_type import (
    SDCCAProviderType,
)


def covered_expenses(spm_unit, period, eligible):
    year = period.this_year
    unit_bill = "spm_unit_pre_subsidy_childcare_expenses"
    pooled = spm_unit(unit_bill, period)
    person = spm_unit.members
    name = "pre_subsidy_childcare_expenses"
    # An automatic share of a family bill gives no evidence of a child's cost.
    entries = entered_values(person, name, year)
    if entries is None:
        return pooled
    entered = np.array([value is not None for value in entries])
    if not entered.any():
        return pooled
    charges = where(entered, stored_cents(person(name, year)), 0)
    in_care = person("childcare_hours_per_week", year) > 0
    payer = (
        person("is_tax_unit_head_or_spouse", year)
        | (person("own_children_in_household", year) > 0)
        | ~person("is_child", year)
    )
    # Accept an entered zero as free care only if the other children's
    # charges account for the whole bill.
    unresolved = (in_care & ~entered) | ((charges > 0) & payer) | (charges < 0)
    total = stored_cents(spm_unit(unit_bill, year))
    complete = ~spm_unit.any(unresolved) & (spm_unit.sum(charges) == total)
    covered = spm_unit.sum(charges * eligible)
    # An ineligible child needs no authorized hours to account for the
    # entire bill. Keep the hours check for a partial covered amount.
    free = (covered == 0) & spm_unit.any(eligible & in_care & entered)
    mixed = (covered > 0) & ~spm_unit.any((charges > 0) & ~in_care)
    allocated = complete & (covered < total) & (free | mixed)
    return where(allocated, covered / (100 * MONTHS_IN_YEAR), pooled)


def regular_ceiling(person, period, p):
    hours = max_(person("childcare_hours_per_week", period.this_year), 0)
    if p.uses_weekly_rates:
        weekly_rate = person("sd_cca_weekly_rate", period)
        return (
            weekly_rate.astype(np.float64)
            * (hours > 0)
            * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        )
    if not p.hourly.available:
        return person.filled_array(0)
    # Section 8 rounds weekly need up after converting to monthly hours.
    # In float32, 50 * 4.3 gives 215.0000153 and adds a spurious hour.
    monthly_hours = np.ceil(hours.astype(np.float64) * p.hourly.weeks_per_month)
    return person("sd_cca_hourly_rate", period) * monthly_hours


def limited_time_ceiling(person, period, p, service):
    # BEES 10.2.4 assigns Limited Time to after-school-only care.
    if not p.uses_weekly_rates:
        hours = service.time_category.part_time_min_hours - 1
        monthly_hours = np.ceil(hours * p.hourly.weeks_per_month)
        return person("sd_cca_hourly_rate", period) * monthly_hours
    # The ordinary weekly rate is zero without entered hours.
    region = person.household("sd_cca_region", period)
    provider = person("sd_cca_provider_type", period)
    rate = select(
        [
            provider == SDCCAProviderType.FAMILY_DAY_CARE,
            provider == SDCCAProviderType.INFORMAL,
        ],
        [
            p.weekly.family_day_care[region].SCHOOL_AGE.LIMITED_TIME,
            p.weekly.informal.LIMITED_TIME,
        ],
        default=p.weekly.licensed_center[region].SCHOOL_AGE.LIMITED_TIME,
    )
    approved = person("sd_cca_special_needs_rate_approved", period)
    return (
        rate
        * where(approved, p.special_needs_multiplier, 1)
        * WEEKS_IN_YEAR
        / MONTHS_IN_YEAR
    )


class sd_cca(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota Child Care Assistance benefit amount"
    definition_period = MONTH
    defined_for = "sd_cca_eligible"
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:15",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:16",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=45",
        # PDF pages 18-24.
        "https://web.archive.org/web/20251031171652/https://dss.sd.gov/docs/childcare/assistance/Subsidy_Manual.pdf#page=18",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.rates
        if not p.uses_weekly_rates and not p.hourly.available:
            return 0
        person = spm_unit.members
        is_eligible_child = person("sd_cca_eligible_child", period)
        ceiling = regular_ceiling(person, period, p)
        max_reimbursement = spm_unit.sum(ceiling * is_eligible_child)
        # Family expenses pool the per-child ceilings. Both eras subtract the
        # co-payment after applying the billed-expense ceiling.
        actual_expenses = covered_expenses(spm_unit, period, is_eligible_child)
        year = period.this_year
        # The service definitions first appear with the August 2026
        # schedule. Use the payment month's rates in both eras.
        service = (
            parameters(period).gov.states.sd.dss.cca
            if p.uses_weekly_rates
            else parameters("2026-08-01").gov.states.sd.dss.cca
        )
        age = person("age", year)
        school_age = (age >= p.hourly.age_group.preschool_age_limit) | (
            (age * MONTHS_IN_YEAR >= service.age_group.school_age_min_months)
            & person("is_in_k12_school", year)
        )
        charges = stored_cents(person("after_school_expenses", year))
        after_school = max_(charges, 0) / (100 * MONTHS_IN_YEAR)
        no_hours = person("childcare_hours_per_week", year) <= 0
        limit = where(
            no_hours, limited_time_ceiling(person, period, p, service), ceiling
        )
        covered = min_(after_school, limit) * school_age * is_eligible_child
        actual_expenses = actual_expenses + spm_unit.sum(covered)
        # Entered hours already count toward the family ceiling. Only the
        # covered after-school charge can add to it when hours are absent.
        max_reimbursement = max_reimbursement + spm_unit.sum(covered * no_hours)
        capped_expenses = min_(actual_expenses, max_reimbursement)
        copay = spm_unit("sd_cca_copay", period)
        return max_(capped_expenses - copay, 0)
