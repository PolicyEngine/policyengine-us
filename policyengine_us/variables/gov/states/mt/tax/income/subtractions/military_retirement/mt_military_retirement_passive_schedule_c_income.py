from policyengine_us.model_api import *


class mt_military_retirement_passive_schedule_c_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Passive Schedule C income for the Montana working military retiree exemption"
    )
    definition_period = YEAR
    unit = USD
    documentation = (
        "Enter the current year's signed net income or loss from passive "
        "Schedule C activities already included in total_self_employment_income. "
        "The wage cap estimate removes this amount before flooring Schedule C "
        "income at zero."
    )
    reference = "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3"
    defined_for = StateCode.MT
