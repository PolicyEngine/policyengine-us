from policyengine_us.model_api import *


class ms_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Mississippi UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=85",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/properly-report-earnings/",
    )

    def formula(person, period, parameters):
        # § 71-5-505(1): the weekly benefit amount less the part of the week's
        # wages in excess of $40, computed to the next lower dollar. The
        # payment reaches zero when wages reach the weekly benefit amount plus
        # $40, the part-total unemployment limit in MDES Regulation 313.00.
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.partial
        weekly_benefit_amount = person("ms_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("ms_ui_gross_weekly_earnings", period), 0)
        earnings_reduction = max_(gross_weekly_earnings - p.disregard, 0)
        return np.floor(max_(weekly_benefit_amount - earnings_reduction, 0))
