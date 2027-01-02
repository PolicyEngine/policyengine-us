from policyengine_us.model_api import *


class medical_expense_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "Health insurance premiums for medical expense definitions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Person-level non-pretax health insurance premiums for medical expense "
        "definitions. Uses a nonzero direct health_insurance_premiums input; "
        "otherwise takes the higher of health_insurance_premiums_without_medicare_part_b "
        "and other_health_insurance_premiums, plus the modeled Medicare Part B "
        "premium for Part B enrollees. Excludes the disjoint "
        "pre_tax_health_insurance_premiums input. Consumers whose rules count "
        "pretax payroll payments add that separate input once; tax deductions "
        "that exclude them use this aggregate alone."
    )

    def formula(person, period, parameters):
        direct = person("health_insurance_premiums", period)
        # The other premiums are a part of the premiums without Medicare Part B,
        # so the higher of the two counts, once.
        non_medicare = max_(
            person("health_insurance_premiums_without_medicare_part_b", period),
            person("other_health_insurance_premiums", period),
        )
        part_b_enrolled = person("medicare_part_b_enrolled", period)
        medicare_part_b = person("medicare_part_b_premium", period) * part_b_enrolled
        decomposed = non_medicare + medicare_part_b
        return where(direct != 0, direct, decomposed)
