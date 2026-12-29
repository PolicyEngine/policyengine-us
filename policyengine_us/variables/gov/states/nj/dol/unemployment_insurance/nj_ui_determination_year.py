from policyengine_us.model_api import *


class nj_ui_determination_year(Variable):
    value_type = int
    entity = Person
    label = "New Jersey UI weekly benefit rate determination year"
    documentation = """
    Calendar year in which New Jersey determined the claim's weekly benefit
    rate under N.J.S.A. 43:21-3(c)(3). Enter it for each modeled year of
    the claim. Zero means no determination year was entered.
    """
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"

    def calculate_output(simulation, variable_name, period):
        # As with the start day, prevent Core from carrying the input forward.
        return simulation.calculate(variable_name, period)
