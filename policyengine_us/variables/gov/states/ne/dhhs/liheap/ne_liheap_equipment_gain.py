from policyengine_us.model_api import *


class ne_liheap_equipment_gain(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP equipment gain after nonfarm losses and before farm losses"
    defined_for = StateCode.NE
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        # 475 NAC 3-002.04(B)(v), page 38.
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=38",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        # Use nonfarm losses first because they cannot offset other income.
        # Assume the gain belongs to the business with the loss, partnerships
        # and S corporations included.
        loss = (
            max_(-person("self_employment_income", period), 0)
            + max_(-person("sstb_self_employment_income", period), 0)
            + max_(-person("partnership_income", period), 0)
            + max_(-person("s_corp_income", period), 0)
        )
        gain = tax_unit.sum(person("other_net_gain_person", period) * filer)
        return max_(gain - tax_unit.sum(loss * filer), 0)
