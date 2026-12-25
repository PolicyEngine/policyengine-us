from policyengine_us.model_api import *


class or_erdc_full_time_rate_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC pays the full-time monthly rate for the child"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        # January 2027 edition, PDF page 453
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=453",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc.hours.full_time_threshold
        hours = person("or_erdc_payable_hours", period)
        provider_type = person("or_erdc_provider_type", period)
        types = provider_type.possible_values
        standard_provider = (provider_type == types.STANDARD_FAMILY) | (
            provider_type == types.STANDARD_CENTER
        )
        full_time_hours = where(standard_provider, p.standard, p.licensed)
        # The worker guide pays the full-time monthly rate to the primary
        # provider only and prices a secondary provider by the hour.
        primary_provider = person("or_erdc_provider_is_primary", period)
        # Hours are stored in single precision, so allow a few storage steps
        # below the threshold.
        storage_steps = 1e-4
        return primary_provider & (hours >= full_time_hours - storage_steps)
