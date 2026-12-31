from policyengine_us.model_api import *


class or_erdc_part_time_rate_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC pays the part-time monthly rate for the child"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        "https://www.oregon.gov/delc/providers/Documents/Provider%20Rate%20Increase%20For%20Jan%202026_Phase%202_ENG.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc.hours
        hours = person("or_erdc_payable_hours", period)
        provider = person("or_erdc_provider_type", period)
        types = provider.possible_values
        standard = (provider == types.STANDARD_FAMILY) | (
            provider == types.STANDARD_CENTER
        )
        return (
            person("or_erdc_part_time_billing_approved", period)
            & person("or_erdc_provider_is_primary", period)
            & ~standard
            & (hours >= 63)
            & (hours < p.full_time_threshold.licensed)
        )


class or_erdc_maximum_monthly_rate(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC maximum monthly provider reimbursement"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        # PDF pages 2-5
        "https://www.oregon.gov/delc/providers/Documents/Provider%20Rate%20Increase%20For%20Jan%202026_Phase%202_ENG.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        hours = person("or_erdc_payable_hours", period)
        provider_type = person("or_erdc_provider_type", period)
        area = person("or_erdc_provider_area", period)
        age_group = person("or_erdc_age_group", period)
        hourly_rate = p.rates.hourly[area][provider_type][age_group]
        monthly_rate = p.rates.monthly[area][provider_type][age_group]
        # OAR 414-175-0075(3)(a)-(e) caps hourly payment at the full-time rate.
        # The model defaults to hourly below the full-time threshold. The
        # part-time monthly rate requires a request by an enhanced or licensed
        # primary provider that customarily bills all families at that rate.
        # The high needs supplement in OAR 414-175-0076 requires a
        # Department-assessed factor.
        full_time = person("or_erdc_full_time_rate_applies", period)
        hourly_payment = min_(hourly_rate * hours, monthly_rate)
        part_time = person("or_erdc_part_time_rate_applies", period)
        # The 2024 and 2026 inserts give 75% rounded to a whole dollar.
        part_time_rate = np.floor(monthly_rate * 0.75 + 0.5)
        return select(
            [full_time, part_time],
            [monthly_rate, part_time_rate],
            default=hourly_payment,
        )
