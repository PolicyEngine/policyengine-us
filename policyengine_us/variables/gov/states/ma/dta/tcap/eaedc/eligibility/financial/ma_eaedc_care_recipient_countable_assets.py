from policyengine_us.model_api import *


class ma_eaedc_care_recipient_countable_assets(Variable):
    value_type = float
    entity = Person
    label = "Countable assets of a Massachusetts EAEDC care recipient"
    documentation = (
        "Defaults to the person's bank accounts, stocks and bonds. Supply "
        "the verified total if other countable assets or exclusions apply."
    )
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/files/documents/2018/02/26/704.pdf#page=62"

    def formula(person, period, parameters):
        return add(
            person,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
