from policyengine_us.model_api import *


class or_erdc_maximum_monthly_rate(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC maximum monthly provider reimbursement"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        "https://www.oregon.gov/delc/providers/Documents/Provider%20Rate%20Increase%20For%20Jan%202026_Phase%202_ENG.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        authorized_hours = person("or_erdc_monthly_care_hours", period)
        return _rate_for_hours(person, period, p, authorized_hours)

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        authorized_hours = person("or_erdc_monthly_care_hours", period)
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        monthly_hours = weekly_hours * p.hours.authorized.weekly_to_monthly
        # Remove floating-point noise before rounding up to whole hours.
        billed_hours = np.ceil(np.round(monthly_hours, 4))
        hours = where(
            weekly_hours > 0, min_(billed_hours, authorized_hours), authorized_hours
        )
        return _rate_for_hours(person, period, p, hours)


def _rate_for_hours(person, period, p, hours):
    provider_type = person("or_erdc_provider_type", period)
    area = person("or_erdc_provider_area", period)
    age_group = person("or_erdc_age_group", period)
    hourly_rate = p.rates.hourly[area][provider_type][age_group]
    monthly_rate = p.rates.monthly[area][provider_type][age_group]
    types = provider_type.possible_values
    standard_provider = (provider_type == types.STANDARD_FAMILY) | (
        provider_type == types.STANDARD_CENTER
    )
    # OAR 414-175-0075(3)(a)-(e) caps hourly payment at the full-time rate.
    # The model defaults to hourly below the full-time threshold. The
    # part-time monthly rate requires a request by an enhanced or licensed
    # primary provider that customarily bills all families at that rate.
    # The high needs supplement in OAR 414-175-0076 requires a
    # Department-assessed factor.
    full_time_hours = where(
        standard_provider,
        p.hours.full_time_threshold.standard,
        p.hours.full_time_threshold.licensed,
    )
    hourly_payment = min_(hourly_rate * hours, monthly_rate)
    return where(hours >= full_time_hours, monthly_rate, hourly_payment)
