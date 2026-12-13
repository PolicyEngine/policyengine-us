from policyengine_us.model_api import *


class id_ui_max_weeks(Variable):
    """Idaho duration table for the claimant's wage ratio and applicable rate.

    Each cell of the Idaho Code § 72-1367(3) table equals the 8% or higher
    column for the wage ratio, less one week per rate column below 8%, but
    no fewer than ten weeks. Ratios above 4.00 take the top row. The rate is
    a direct input because PolicyEngine has no source for the official
    forecasted series named by Idaho Code § 72-1367(3).
    """

    value_type = int
    entity = Person
    label = "Idaho UI maximum full weeks of benefit entitlement"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.duration
        base_period_wages = person("id_ui_base_period_wages", period)
        high_quarter_wages = person("id_ui_high_quarter_wages", period)
        ratio = np.where(
            high_quarter_wages > 0, base_period_wages / high_quarter_wages, 0
        )
        rate = person("id_ui_forecasted_unemployment_rate", period)
        base_weeks = p.base_weeks.calc(ratio)
        reduction = p.rate_reduction.calc(rate)
        return where(base_weeks > 0, max_(base_weeks - reduction, p.minimum_weeks), 0)
