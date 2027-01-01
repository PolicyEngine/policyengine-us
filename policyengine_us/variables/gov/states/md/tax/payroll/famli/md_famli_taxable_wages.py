from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import (
    get_override_branch,
    open_temporarily,
)
from policyengine_us.variables.gov.states.md.tax.payroll.famli.md_famli_employer_pickup import (
    md_famli_undeducted_share,
)


def md_famli_wages_added_to_pay(person, period, pay):
    """Taxable dependent care benefits less 401(k) deferrals, for each worker.

    Maryland FAMLI wages before their floor and cap are ``pay`` less FICA
    pre-tax contributions plus this amount. ``pay`` is employment_income, or,
    from employer_payroll_tax_fixed_employer_cost_change, the pay before that
    change, which employment_income includes.
    """
    benefits = person("dependent_care_employer_benefits", period)
    employer_pays = md_famli_undeducted_share(person, period) > 0
    if np.any(employer_pays) and np.any(benefits > 0):
        # Calculate the section 129 exclusion on pay before the pickup.
        # The pickup itself depends on the Maryland wage base.
        name = "md_famli_before_employer_pickup"
        # Under a name this simulation reads, the overrides would land in the
        # caller's own branch, so take one that it doesn't.
        while name in person.simulation._get_visible_branch_names():
            name += "_"
        overrides = {
            "md_famli_employer_pickup": np.zeros_like(benefits),
            # Set, not recalculated: the wage change it includes reads this.
            "employment_income": pay,
        }
        with open_temporarily(
            person.simulation,
            name,
            lambda: get_override_branch(
                person.simulation, name, period, overrides, inherit_calculated=False
            ),
        ) as branch:
            taxable_childcare = branch.calculate(
                "taxable_dependent_care_benefits", period
            )
    else:
        taxable_childcare = person("taxable_dependent_care_benefits", period)
    deferrals = add(
        person,
        period,
        ["traditional_401k_contributions", "roth_401k_contributions"],
    )
    return taxable_childcare - deferrals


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
        "exclusion for Maryland payroll before employer pickup. It also "
        "leaves out the pickup itself (md_famli_employer_pickup), which "
        "Maryland's FAMLI sources don't address. Household state "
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
        added = md_famli_wages_added_to_pay(person, period, wages)
        covered_wages = max_(wages - fica_deductions + added, 0)
        return min_(
            covered_wages, parameters(period).gov.irs.payroll.social_security.cap
        )
