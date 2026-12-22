from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.reported_qbi_tips import (
    qualified_tips_in_qbi,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.reported_qualified_tips import (
    qualified_tips_for_deduction,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction import (
    apply_tip_deduction_limits,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction_eligible_person import (
    has_eligible_tip_deduction_ssn,
)


class qbi_tip_income_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Deductible tips excluded from qualified business income"
    unit = USD
    definition_period = YEAR
    defined_for = "business_is_qualified"
    reference = "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101"

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.tip_income
        if not p.in_effect:
            return 0

        qualified_tips = max_(0, qualified_tips_for_deduction(person, period))
        qbi_tips = min_(
            qualified_tips, qualified_tips_in_qbi(person, period, qualified_tips)
        )
        if not np.any(qbi_tips > 0):
            return 0

        tax_unit = person.tax_unit
        filer = person("tip_income_deduction_eligible_person", period)
        return_tips = tax_unit.sum(qualified_tips * filer)
        # Allocate a limited deduction in proportion to qualified tips.
        filer_share = np.divide(
            qbi_tips * filer,
            return_tips,
            out=np.zeros_like(qbi_tips),
            where=return_tips > 0,
        )
        filer_exclusion = min_(
            qbi_tips, tax_unit("tip_income_deduction", period) * filer_share
        )

        # Dependents' tips are on their own returns and use their own AGI.
        dependent = (
            person("is_tax_unit_dependent", period)
            & (qbi_tips > 0)
            & has_eligible_tip_deduction_ssn(person, period, p)
        )
        if not np.any(dependent):
            return filer_exclusion

        dependent_deduction = apply_tip_deduction_limits(
            qualified_tips,
            person("dependent_adjusted_gross_income", period),
            p.phase_out.start.SINGLE,
            p,
        )
        dependent_share = np.divide(
            qbi_tips,
            qualified_tips,
            out=np.zeros_like(qbi_tips),
            where=qualified_tips > 0,
        )
        return where(dependent, dependent_deduction * dependent_share, filer_exclusion)
