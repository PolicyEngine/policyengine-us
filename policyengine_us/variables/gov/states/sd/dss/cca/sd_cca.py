from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_income_eligible import (
    stored_cents,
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
    # A zero can be a website default. Require the other children's
    # charges to account for the whole bill before accepting free care.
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
        # PDF pages 18-24.
        "https://web.archive.org/web/20251031171652/https://dss.sd.gov/docs/childcare/assistance/Subsidy_Manual.pdf#page=18",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.rates
        person = spm_unit.members
        is_eligible_child = person("sd_cca_eligible_child", period)
        if p.uses_weekly_rates:
            # The weekly schedule starts at one hour of care per week.
            in_care = person("childcare_hours_per_week", period.this_year) > 0
            weekly_rate = person("sd_cca_weekly_rate", period)
            weekly_to_monthly = WEEKS_IN_YEAR / MONTHS_IN_YEAR
            max_reimbursement = (
                spm_unit.sum(weekly_rate * is_eligible_child * in_care)
                * weekly_to_monthly
            )
        else:
            if not p.hourly.available:
                return 0
            hourly_rate = person("sd_cca_hourly_rate", period)
            # Care hours stand in for DSS-authorized weekly need. Section 8
            # converts weekly need with 4.3; rounding up matches its example
            # of 45 weekly hours becoming 194 monthly hours. DSS imposes no
            # general monthly cap on ordinary CCA authorized hours.
            hours = max_(person("childcare_hours_per_week", period.this_year), 0)
            # Multiply in float64. In float32, 50 * 4.3 gives 215.0000153,
            # and rounding up would add an hour to DSS's 215.
            monthly_hours = np.ceil(hours.astype(np.float64) * p.hourly.weeks_per_month)
            max_reimbursement = spm_unit.sum(
                hourly_rate * monthly_hours * is_eligible_child
            )
        # Family expenses pool the per-child ceilings. Both eras subtract the
        # co-payment after applying the billed-expense ceiling.
        actual_expenses = covered_expenses(spm_unit, period, is_eligible_child)
        # The regular bill excludes separate after-school charges. Use the
        # DSS school-age band and keep the family's existing authorized cap.
        year = period.this_year
        school_age = person("age", year) >= p.hourly.age_group.preschool_age_limit
        after_school = max_(person("after_school_expenses", year), 0)
        actual_expenses = (
            actual_expenses
            + spm_unit.sum(after_school * school_age * is_eligible_child)
            / MONTHS_IN_YEAR
        )
        capped_expenses = min_(actual_expenses, max_reimbursement)
        copay = spm_unit("sd_cca_copay", period)
        return max_(capped_expenses - copay, 0)
