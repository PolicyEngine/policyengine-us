from policyengine_us.model_api import *


class GAPowerIQDElectricityProvider(Enum):
    # The electric company named on the bill. Rider IQD-1 is available only
    # to customers in Georgia Power Company's service area.
    GEORGIA_POWER = "Georgia Power"
    OTHER = "Other electricity provider"
    # The company was not reported. It is treated as a Georgia Power account.
    UNSPECIFIED = "Unspecified"


class ga_power_iqd_electricity_provider(Variable):
    value_type = Enum
    entity = Household
    possible_values = GAPowerIQDElectricityProvider
    default_value = GAPowerIQDElectricityProvider.UNSPECIFIED
    definition_period = YEAR
    label = "Georgia Power IQD electricity provider"
    defined_for = StateCode.GA
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf"
    )
