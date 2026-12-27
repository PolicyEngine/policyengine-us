from policyengine_us.model_api import *


class pa_liheap_blended_fuel(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Heats with Pennsylvania LIHEAP Blended Fuel"
    documentation = "Whether the household's primary fuel is Blended Fuel, which Pennsylvania LIHEAP defines strictly as a 50/50 blend of fuel oil and kerosene (fuel code 708). Set heating_type to fuel oil or kerosene and enter the bill in fuel_oil_expense, which holds the bill for both fuels; the flag has no effect with any other heating_type."
    defined_for = StateCode.PA
    default_value = False
    reference = "http://services.dpw.state.pa.us/oimpolicymanuals/liheap/638_LIHEAP_Program_Benefits/638.3_Benefit_Calculation.htm"
