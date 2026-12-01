from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch


class md_famli_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Maryland FAMLI taxable wages"
    documentation = (
        "Wages subject to Maryland Family and Medical Leave Insurance "
        "contributions: Maryland unemployment insurance wages, capped at the "
        "Social Security wage base. The model excludes 401(k) deferrals paid "
        "to qualified trusts and qualifying pre-tax deductions, and includes "
        "taxable dependent care benefits. It measures the dependent care "
        "exclusion for Maryland payroll before employer pickup. Household state "
        "proxies work state, and the model applies a single wage cap to each "
        "worker's combined wages."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8.3-601&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8.3-101&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-101&enactments=false",
        "https://regs.maryland.gov/us/md/exec/comar/09.42.02.04",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.01.14",
        "https://labor.maryland.gov/employment/empguide/empguide.pdf#page=19",
    )

    def formula(person, period, parameters):
        return min_(
            person("payroll_tax_gross_wages", period),
            parameters(period).gov.irs.payroll.social_security.cap,
        )

    def formula_2027_01_01(person, period, parameters):
        wages = person("employment_income", period)
        fica_deductions = person("fica_pre_tax_contributions", period)
        is_md = person.household("state_code", period) == StateCode.MD
        deducted = person("state_payroll_premium_deduction_share", period)
        benefits = person("dependent_care_employer_benefits", period)
        if np.any(is_md & (deducted < 1)) and np.any(benefits > 0):
            # Calculate the section 129 exclusion on pay before the pickup.
            # The pickup itself depends on the Maryland wage base.
            simulation = person.simulation
            branch_name = "md_famli_before_employer_pickup"
            branch = get_override_branch(
                simulation,
                branch_name,
                period,
                {"md_famli_employer_pickup": np.zeros_like(wages)},
                inherit_calculated=False,
            )
            try:
                taxable_childcare = branch.calculate(
                    "taxable_dependent_care_benefits", period
                )
            finally:
                del simulation.branches[branch_name]
        else:
            taxable_childcare = person("taxable_dependent_care_benefits", period)
        deferrals = add(
            person,
            period,
            ["traditional_401k_contributions", "roth_401k_contributions"],
        )
        covered_wages = max_(wages - fica_deductions + taxable_childcare - deferrals, 0)
        return min_(
            covered_wages, parameters(period).gov.irs.payroll.social_security.cap
        )
