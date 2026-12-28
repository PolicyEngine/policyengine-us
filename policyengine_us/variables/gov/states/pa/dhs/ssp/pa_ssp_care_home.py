from policyengine_us.model_api import *


class PASSPCareHome(Enum):
    DOMICILIARY_CARE = "State-certified domiciliary care home"
    PERSONAL_CARE = "Licensed personal care home, certified for the supplement"
    NONE = "Not in a certified care home"
    NOT_STATED = "Not stated, counted as not in a certified care home"


class pa_ssp_care_home(Variable):
    value_type = Enum
    entity = Person
    label = "Pennsylvania SSP certified care home"
    definition_period = MONTH
    defined_for = StateCode.PA
    possible_values = PASSPCareHome
    default_value = PASSPCareHome.NOT_STATED
    documentation = """
    A couple's rules change in the month after the move into a care home. A run
    for one year doesn't show the December before it, so someone in a care home
    in January counts as living there already. For a move in January, enter NONE
    for that December. NOT_STATED marks people who leave a month out, so that
    one household's entry says nothing about another household.
    """
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.22.html",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k1",
    )
