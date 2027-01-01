from policyengine_us.model_api import *


class oh_exemption_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ohio Exemption Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/ohio/2022/title-57/chapter-5747/section-5747-022/"
    )
    defined_for = StateCode.OH

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.oh.tax.income.credits.exemption

        # Modified adjusted gross income less exemptions (R.C. 5747.022).
        modified_agi = tax_unit("oh_modified_agi", period)
        personal_exemptions = tax_unit("oh_personal_exemptions", period)
        # Per tax form, amount can be negative
        modified_agi_less_exemptions = modified_agi - personal_exemptions
        # The statute pays the credit only below $30,000, not at it.
        amount_per_exemption = p.amount.calc(modified_agi_less_exemptions)

        # Ohio applies the IRC 152 dependent tests from 2025 in the model.
        if period.start.year >= 2025:
            exemptions = add(
                tax_unit, period, ["oh_personal_exemptions_eligible_person"]
            )
        else:
            exemptions = tax_unit("exemptions_count", period)

        return amount_per_exemption * exemptions
