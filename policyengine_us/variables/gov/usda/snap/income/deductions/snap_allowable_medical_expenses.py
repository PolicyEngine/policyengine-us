from policyengine_us.model_api import *


class snap_allowable_medical_expenses(Variable):
    value_type = float
    entity = Person
    label = "SNAP allowable medical expenses"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://uscode.house.gov/us/usc/t7/s2014/#e-5",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(3)(iv)",
    ]
    documentation = (
        "Medical expenses allowable for SNAP's excess medical expense "
        "deduction. Federal statute allows actual allowable medical expenses "
        "incurred by elderly or disabled household members, excluding special "
        "diets, above the monthly disregard. The SNAP regulation identifies "
        "allowable costs including medical and dental care, prescription "
        "drugs, practitioner-approved over-the-counter medication, health "
        "insurance premiums, Medicare premiums, cost sharing, medical "
        "supplies, transportation, and related services. Current modeling "
        "uses health insurance premiums and other medical expenses, excluding "
        "general over-the-counter health expenses. Employee-paid premiums "
        "include both pretax payroll deductions and the disjoint non-pretax "
        "premium amounts."
    )

    adds = [
        "medical_expense_health_insurance_premiums",
        "pre_tax_health_insurance_premiums",
        "other_medical_expenses",
    ]
