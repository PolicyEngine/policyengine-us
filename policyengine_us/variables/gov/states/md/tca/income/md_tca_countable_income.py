from policyengine_us.model_api import *


class md_tca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0904%20Deductions%20and%20Expenses%20rev%2011.22.1.doc",
    )
    documentation = "For TCA, child_support_expense represents verified payments to people outside the assistance unit."

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["md_tca_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2022_12_01(spm_unit, period, parameters):
        income = md_tca_countable_income.formula(spm_unit, period, parameters)
        return deduct_support_paid(spm_unit, period, income)


def deduct_support_paid(spm_unit, period, income):
    support_paid = add(spm_unit, period, ["child_support_expense"])
    return income - min_(max_(support_paid, 0), max_(income, 0))
