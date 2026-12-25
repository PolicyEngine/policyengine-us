from policyengine_us.model_api import *


def get_or_erdc_hours_bought(person, period, p):
    """Hours that a caretaker's earnings buy at the minimum wage, up to full time.

    Infinite unless a caretaker in the unit earns less than the minimum wage. With
    two such caretakers the lower hours apply, as the lowest work hours do in
    or_erdc_caretaker_weekly_need_hours.
    """
    minimum_wage = person("or_erdc_applicable_minimum_wage", period)
    # or_erdc_countable_earned_income drops the earnings of a caretaker under
    # 18. This limit is about the wage, so it reads the earnings themselves.
    earned_sources = p.income.countable_income.earned_sources
    earnings = max_(add(person, period, earned_sources), 0)
    weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
    monthly_hours = weekly_hours * p.hours.authorized.weekly_to_monthly
    # Amounts are stored in single precision, so earnings equal to the minimum
    # wage can fall a few storage steps short of it.
    storage_steps = 1e-6
    minimum_earnings = minimum_wage * monthly_hours * (1 - storage_steps)
    # As in or_erdc_caretaker_weekly_need_hours, leave out a second caretaker who
    # is excused as unable to provide care.
    caretaker = person("is_tax_unit_head_or_spouse", period.this_year)
    multiple_caretakers = person.spm_unit.sum(caretaker) > 1
    excused = multiple_caretakers & person("is_disabled", period.this_year)
    below_minimum_wage = caretaker & ~excused & (earnings < minimum_earnings)
    hours_bought = np.full(earnings.shape, np.inf)
    np.divide(earnings, minimum_wage, out=hours_bought, where=below_minimum_wage)
    # OAR 414-175-0075(8)(b) stops these hours at full time, before the 125 percent.
    full_time = p.hours.max_minimum_wage_hours
    np.minimum(hours_bought, full_time, out=hours_bought, where=below_minimum_wage)
    # Reading through person.spm_unit gives each member the unit's lowest value.
    return person.spm_unit.min(hours_bought)


class or_erdc_payable_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    label = "Oregon ERDC payable child care hours"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        # January 2027 edition, PDF page 437
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=437",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        charged_hours = person("or_erdc_charged_hours", period)
        authorized_hours = person("or_erdc_monthly_care_hours", period)
        # OAR 414-175-0075(8)(a)(A) limits payable hours to 125 percent of the
        # authorized hours. For a caretaker who earns less than the minimum
        # wage, (8)(b) limits them to 125 percent of the hours that the
        # anticipated earnings buy at that wage.
        hours_bought = get_or_erdc_hours_bought(person, period, p)
        limit = min_(authorized_hours, hours_bought) * p.hours.payable_limit_rate
        return min_(charged_hours, limit)
