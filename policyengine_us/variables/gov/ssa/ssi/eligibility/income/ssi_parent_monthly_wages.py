from policyengine_us.model_api import *


class ssi_parent_monthly_wages(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    label = "Monthly gross wages for SSI parental deeming"
    documentation = (
        "Enter gross wages before pretax premiums on the parent for each "
        "known month. Zero means no wages. Negative or omitted entries "
        "retain the annual average. Entered months take precedence even "
        "when their sum differs from annual employment income. Other "
        "earnings and pretax premiums retain their annual averages. "
        "A monthly ssi_earned_income entry takes precedence over this entry. "
        "The model counts wages in the month received, so a November or "
        "December raise lowers this year's payment here even though SSI "
        "pays continuing recipients based on income two months earlier "
        "and would apply the raise next year."
    )
    reference = "https://www.ecfr.gov/current/title-20/section-416.1165"

    def formula(person, period, parameters):
        # Missing months use the annual average, never a previous month's pay.
        return person.filled_array(-1)
