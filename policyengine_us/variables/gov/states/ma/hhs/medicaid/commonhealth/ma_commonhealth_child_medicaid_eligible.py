from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class ma_commonhealth_child_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MA
    label = "MassHealth CommonHealth child covered outside CHIP"
    documentation = (
        "Table 3 preserves CHIP for an uninsured child who qualifies there. "
        "Use coverage at application and report this result directly if "
        "the state's Title XXI allotment has been exhausted."
    )
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ma-masshealth-wftc-overlay-09252026.pdf#page=49"

    def formula_2026(person, period, parameters):
        eligible = person("ma_commonhealth_child_eligible", period)
        if not eligible.any():
            return False
        p = parameters(period).gov.hhs.chip
        # Test the CHIP conditions before this Medicaid award. Including
        # modeled Medicaid enrollment here would make eligibility circular.
        coverage = [
            source
            for source in p.disqualifying_health_coverage
            if source != "medicaid_enrolled"
        ]
        chip = (
            person("is_chip_immigration_status_eligible", period)
            & medicaid_income_eligible(
                person, period, parameters, p.child.income_limit.MA, chip=True
            )
            & ~any_(person, period, coverage)
        )
        return eligible & ~chip
