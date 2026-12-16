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
        billed_hours_name = "or_erdc_monthly_billed_hours"
        billed_hours = person(billed_hours_name, period)
        missing_bill = person.get_holder(billed_hours_name).variable.default_value
        # OAR 414-175-0075(8)(a)(A) sets the ordinary payable-hours limit.
        payable_hours = min_(np.ceil(max_(billed_hours, 0)), authorized_hours * 1.25)
        hours = where(billed_hours == missing_bill, authorized_hours, payable_hours)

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
