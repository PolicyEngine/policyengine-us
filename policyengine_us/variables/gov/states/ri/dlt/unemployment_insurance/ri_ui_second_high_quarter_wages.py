from policyengine_us.model_api import *


class ri_ui_two_quarters_with_wages(Variable):
    documentation = """
    Confirm for this claimant and year only when exactly two quarters had
    wages. With no reported second quarter, this makes the positive balance
    after the highest quarter exact if it does not exceed the highest.
    """

    value_type = bool
    entity = Person
    label = "Exactly two Rhode Island UI base-period quarters had wages"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.RI
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm"

    def calculate_output(simulation, variable_name, period):
        # An output hook prevents Core from carrying confirmation forward.
        return simulation.calculate(variable_name, period)


class ri_ui_second_high_quarter_wages(Variable):
    documentation = """
    Wages paid in the base-period quarter with the second-highest wages. Leave
    out any quarter already used to set up an earlier valid claim (R.I. Gen.
    Laws § 28-42-3(3)). ri_ui_base_period_wages says which wages to enter,
    including federal service and wages transferred from other states. This is
    a direct input that PolicyEngine cannot derive from annual data.
    Enter the actual second-highest quarter here, including zero if only
    one quarter had wages. This takes priority over any confirmation.
    A blank or negative value gives the lowest feasible weekly rate unless
    ri_ui_two_quarters_with_wages and the wage totals establish the second
    quarter exactly. Equal high and remaining wages alone do not prove it.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
