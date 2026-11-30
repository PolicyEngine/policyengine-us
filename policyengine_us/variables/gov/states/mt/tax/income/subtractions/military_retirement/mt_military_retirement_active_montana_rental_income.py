from policyengine_us.model_api import *


class mt_military_retirement_active_montana_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Nonpassive Montana rental business income for the working military retiree exemption"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Enter the current year's signed net income or loss from a Montana "
        "rental trade or business that qualifies as nonpassive under "
        "26 U.S.C. 469, such as a rental in which a real estate professional "
        "materially participates. Enter only amounts outside the partnership "
        "and S corporation income already included in the wage cap estimate."
    )
    reference = "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3"
    defined_for = StateCode.MT
