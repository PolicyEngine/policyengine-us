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
    Enter all qualifying care by recipient for the grant, for each month or
    for the year. A month without an entry has none. Applicants who paid for
    the month of application in advance enter it for that month.
    With a child under 13 and an older dependent, a positive entry identifies
    who received care and replaces the family's childcare_expenses for the
    grant that month. Zeroes alone leave the family bill unassigned.
    For families on aid with a child under 13, the bill then generally
    counts as that child's care, which the state pays directly, so enter
    qualifying care for an older dependent here, or as that person's charge
    in pre_subsidy_childcare_expenses.
    Qualifying care also includes teens who meet the direct-payment
    exception and the legacy October 1988 exception.
    """

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
