from policyengine_us.model_api import *


class ma_tcap_roomer_and_boarder_income(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Transitional Cash Assistance Program (TCAP) roomer and boarder income after standard business expenses"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-210"  # (F)
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # 106 CMR 704.210(F): payments from a roomer (a room only) or a boarder
        # (a room and meals) outside the assistance unit, less the standard
        # business expense, are gross earned income. The verified
        # actual-expense alternative in (F)(2) and (F)(3) is not modeled.
        p = parameters(
            period
        ).gov.states.ma.dta.tcap.gross_income.roomer_and_boarder.standard_expense_rate
        roomer = person("roomer_income", period)
        boarder = person("boarder_income", period)
        return roomer * (1 - p.roomer) + boarder * (1 - p.boarder)
