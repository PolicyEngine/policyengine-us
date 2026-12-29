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
    Enter all qualifying child care by recipient. One positive entry replaces
    the family's childcare_expenses for that month. With several children,
    remaining costs cannot be assigned without individual entries. Zeroes
    alone leave family expenses available. The disregard covers
    qualifying prepaid care during the initial prorated entitlement period,
    care for teens who meet the direct-payment exception, and the legacy
    October 1988 exception.
    """
