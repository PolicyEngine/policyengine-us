from policyengine_us.model_api import *


class mt_military_retirement_nonpassive_partnership_s_corp_income(Variable):
    value_type = float
    entity = Person
    label = "Nonpassive partnership and S corporation income for the Montana working military retiree exemption"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Partnership and S corporation income less its passive subset. "
        "ARM 42.15.1501(2) leaves income from a passive activity (26 U.S.C. "
        "469(c)) out of the Montana source wage income that caps a working "
        "retiree's exemption, and the Form WMRE line 4 instructions count "
        "only an owner actively engaged in the business."
    )
    reference = (
        "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3",
        # PDF page 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=3",
    )
    defined_for = StateCode.MT
    adds = ["partnership_s_corp_income"]
    subtracts = ["passive_partnership_s_corp_income"]
