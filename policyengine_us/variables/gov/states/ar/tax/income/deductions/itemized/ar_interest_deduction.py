from policyengine_us.model_api import *


class ar_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas interest deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        # Act 155 of 2017, sec. 19; A.C.A. 26-51-415
        "https://www.arkleg.state.ar.us/Acts/FTPDocument?ddBienniumSession=2017%2F2017R&file=155.pdf&path=%2FACTS%2F2017R%2FPublic%2F#page=9",
        # 2025 AR3 instructions, line 8
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf",
    )

    adds = ["interest_deduction", "pre_tcja_mortgage_interest_adjustment"]
