from policyengine_us.model_api import *


class il_tanf_qualifying_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Child care expenses that qualify for the Illinois TANF care disregard"
    unit = USD
    definition_period = MONTH
    reference = "https://www.dhs.state.il.us/page.aspx?item=15234"
    defined_for = StateCode.IL
    documentation = """
    Enter the eligible cost for the child receiving care. The disregard covers
    qualifying prepaid care during the initial prorated entitlement period,
    care for teens who meet the direct-payment exception, and the legacy
    October 1988 exception.
    """
