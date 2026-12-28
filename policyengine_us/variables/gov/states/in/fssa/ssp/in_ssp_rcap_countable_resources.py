from policyengine_us.model_api import *


class in_ssp_rcap_countable_resources(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP individual countable resources at the start of the month"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2600.pdf#page=55"
    unit = USD
    documentation = (
        "The person's own savings on the first day of the month. Leave out "
        "what 405 IAC 2-3-14(a) and (b) exclude by pointing to 42 U.S.C. "
        "1382b and 20 CFR 416.1210, for example a federal tax refund for as "
        "long as it is excluded. Don't add a spouse's savings: the model adds "
        "them only if both spouses live in the same kind of facility. Without "
        "an entry, the year's liquid assets and the equity of a second home "
        "that isn't exempt count."
    )

    def formula(person, period, parameters):
        year = period.this_year
        liquid = person("ssi_countable_resources", year).astype(float)
        value = max_(person("second_residence_value", year).astype(float), 0)
        # Allocate the tax unit's secured debt in proportion to ownership.
        total = person.tax_unit.sum(value)
        debt = person.tax_unit("second_home_mortgage_balance", year) + person.tax_unit(
            "second_home_non_acquisition_debt", year
        )
        equity = value * max_(1 - max_(debt, 0) / where(total > 0, total, 1), 0)
        exempt = person("in_ssp_rcap_second_home_exempt", period)
        return liquid + where(exempt, 0, equity)
