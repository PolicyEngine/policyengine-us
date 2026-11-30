from policyengine_us.model_api import *


class md_famli_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Maryland FAMLI taxable wages"
    documentation = (
        "Wages subject to Maryland Family and Medical Leave Insurance "
        "contributions: Maryland unemployment insurance wages, capped at the "
        "Social Security wage base. The model includes elective 401(k) "
        "deferrals and taxable dependent care benefits and excludes qualifying "
        "pre-tax deductions. Household state proxies work state, "
        "and one person's wages proxy the cap that applies separately to each "
        "job."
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
        taxable_childcare = person("taxable_dependent_care_benefits", period)
        # Add back taxable dependent care before applying the wage floor.
        covered_wages = max_(wages - fica_deductions + taxable_childcare, 0)
        return min_(
            covered_wages, parameters(period).gov.irs.payroll.social_security.cap
        )
