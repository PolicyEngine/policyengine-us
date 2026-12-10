from policyengine_us.model_api import *


class id_ui_max_weeks(Variable):
    """Idaho duration table for the claimant's wage ratio and applicable rate.

    The rate is a direct input because the source pack does not contain the
    official forecasted series named by Idaho Code § 72-1367(3).
    """

    value_type = int
    entity = Person
    label = "Idaho UI maximum full weeks of benefit entitlement"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        base_period_wages = person("id_ui_base_period_wages", period)
        high_quarter_wages = person("id_ui_high_quarter_wages", period)
        ratio = np.where(
            high_quarter_wages > 0, base_period_wages / high_quarter_wages, 0
        )
        rate = person("id_ui_forecasted_unemployment_rate", period)
        upper_bounds = np.array(
            [
                1.60,
                1.80,
                1.92,
                2.01,
                2.08,
                2.14,
                2.21,
                2.29,
                2.38,
                2.49,
                2.61,
                2.75,
                2.91,
                3.10,
                3.32,
                3.56,
                4.00,
            ]
        )
        row_index = np.select(
            [ratio <= bound for bound in upper_bounds],
            np.arange(17),
            default=-10,
        )
        low_rate_weeks = np.select(
            [ratio <= bound for bound in upper_bounds],
            np.array(
                [10, 10, 10, 10, 10, 10, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
            ),
            default=0,
        )
        rate_adjustment = np.select(
            [
                rate < 0.03,
                rate < 0.04,
                rate < 0.05,
                rate < 0.06,
                rate < 0.07,
                rate < 0.08,
            ],
            [0, 1, 2, 3, 4, 5],
            default=6,
        )
        return where(
            ratio >= 1.25, min_(low_rate_weeks + rate_adjustment, 10 + row_index), 0
        )
