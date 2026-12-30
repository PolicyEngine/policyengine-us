from policyengine_us.model_api import *


class or_erdc_provider_is_primary(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    # Without this, an entry for one month also holds for later months.
    calculate_output = calculate_output_add
    label = "Child's provider is the primary provider on the Oregon ERDC case"
    # The model holds one provider for each child, and a child's only provider
    # is the primary one.
    default_value = True
    defined_for = StateCode.OR
    reference = (
        # January 2027 edition, PDF page 453
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=453"
    )


class or_erdc_part_time_billing_approved(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    # Without this, an entry for one month also holds for later months.
    calculate_output = calculate_output_add
    label = "Oregon ERDC approved part-time monthly billing for this provider"
    documentation = (
        "The primary provider customarily bills all families at a part-time "
        "monthly rate and has approval to use it for this child. Enter each "
        "month with the approval, or the whole year."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075"
    )
