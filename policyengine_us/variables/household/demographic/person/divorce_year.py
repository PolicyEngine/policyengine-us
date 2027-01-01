from policyengine_us.model_api import *


class divorce_year(Variable):
    value_type = int
    entity = Person
    label = "Year the divorce or separation instrument governing alimony was executed"
    documentation = (
        "Enter the year the divorce or separation instrument governing "
        "alimony was executed. If a 2018 separation agreement still governs "
        "after a 2021 divorce, enter 2018. If a modification after 2018 "
        "expressly applies the federal repeal to a pre-2019 instrument, "
        "keep the original year and set alimony_agreement_adopts_repeal "
        "for each year it applies. With that election or an instrument "
        "executed after 2018, the recipient excludes alimony from federal "
        "income and the payer cannot deduct it. An omitted year defaults "
        "to 2010, so without the election the recipient includes alimony "
        "in income and the payer can deduct it."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/215"
    definition_period = YEAR
    default_value = 2010
