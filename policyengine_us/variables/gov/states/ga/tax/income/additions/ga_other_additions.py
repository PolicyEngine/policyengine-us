from policyengine_us.model_api import *


class ga_other_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    documentation = (
        "Georgia other additions to federal adjusted gross income reported on "
        "Form 500, Schedule 1, Line 4 (Other) from 2026 (Line 5 before), "
        "entered as a positive amount."
        " Enter interest from other states' municipal bonds in "
        "ga_non_georgia_municipal_bond_interest and taxable catastrophe "
        "savings account amounts in "
        "ga_catastrophe_savings_account_taxable_distributions instead."
    )
    reference = (
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=20",
        # 2026 IT-511, Additions and Schedule 1, Line 4 (PDF pages 21, 49).
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=21",
    )
