from policyengine_us.model_api import *


class PASSPCareHome(Enum):
    DOMICILIARY_CARE = "State-certified domiciliary care home"
    PERSONAL_CARE = "Licensed personal care home, certified for the supplement"
    NONE = "Not in a certified care home"
    UNKNOWN = "Certified care home residence not supplied"


class pa_ssp_care_home(Variable):
    value_type = Enum
    entity = Person
    label = "Pennsylvania SSP certified care home"
    definition_period = MONTH
    defined_for = StateCode.PA
    possible_values = PASSPCareHome
    default_value = PASSPCareHome.UNKNOWN
    documentation = """
    Supply the previous month's care-home status for each current personal care
    resident to establish a move month. Use NONE when the resident was outside
    certified care. With missing history, SSI and the supplement presume
    continuing personal care residence. Medicaid's separate spouse test
    makes that assumption for either kind of care home only in January.

    A run for one year doesn't show the December before it, so someone in a
    personal or domiciliary care home in January counts as living there already
    unless that December is entered. Enter every month of the year. An entry for
    one month holds for the next ones only while no other household enters them.
    Then UNKNOWN marks the people who leave a month out.
    """
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.22.html",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k1",
    )
