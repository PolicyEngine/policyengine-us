from policyengine_us.model_api import *


class ok_military_pay_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma military pay exclusion"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule 511-C line 1: active, Reserve and National Guard military pay "
        "deducted from Oklahoma adjusted gross income, to the extent the pay is "
        "included in federal AGI. Enter military pay in employment_income as well; "
        "military_service_income is the military part of those wages."
    )
    reference = (
        # 68 O.S. 2358(E)(5)(b)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        # PDF page 20, Schedule 511-C line C1
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=20",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        military_pay = person("military_service_income", period)
        # The exclusion only reaches pay that is in federal AGI as wages.
        wages_in_agi = max_(0, person("irs_employment_income", period))
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        excluded = min_(military_pay, wages_in_agi) * head_or_spouse
        return tax_unit.sum(excluded)
