from policyengine_us.model_api import *


class nc_tanf_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Exempt from the federal five-year bar for North Carolina Work First"
    documentation = (
        "Set directly for a qualified noncitizen with a documented exemption "
        "that the immigration status input cannot identify, such as a qualifying "
        "humanitarian parolee or a continuously resident pre-1996 entrant."
    )
    reference = (
        # PDF pages 161-162
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=161",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=14",
    )
    defined_for = StateCode.NC

    def formula_1997_01_01(person, period, parameters):
        status = person("immigration_status", period)
        p = parameters(period).gov.hhs.tanf
        exempt_status = np.isin(
            status.decode_to_str(), p.bar_exempt_immigration_statuses
        )
        # The general parole category also includes people subject to the bar.
        ordinary_parole_category = status == status.possible_values.PAROLED_ONE_YEAR
        military_connected = person("is_snap_alien_military_connected", period)
        return (exempt_status & ~ordinary_parole_category) | military_connected
