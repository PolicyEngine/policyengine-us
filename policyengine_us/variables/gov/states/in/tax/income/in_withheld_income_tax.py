from policyengine_us.model_api import *


class in_withheld_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Indiana withheld income tax"
    defined_for = StateCode.IN
    unit = USD
    definition_period = YEAR
    documentation = (
        "The estimate assumes no Indiana tax is withheld from Social Security "
        "or the deductible portions of civil service pensions and military "
        "retired pay. If any was withheld, enter only the person’s Indiana "
        "state income tax withheld. Include box 17 of Form W-2 and the state "
        "tax withheld from pensions during the year. Form WH-4P asks for it "
        "per payment. Leave out county tax "
        "withheld on wages and taxable pensions (box 19 of Form W-2 and the "
        "county portion on Form WH-4P) because the model calculates county tax."
    )
    reference = (
        "https://www.in.gov/dor/files/dn01.pdf",
        "https://forms.in.gov/download.aspx?id=2464",
        "https://forms.in.gov/Download.aspx?id=17336#page=17",
        "https://forms.in.gov/Download.aspx?id=17336#page=21",
    )

    def formula(person, period, parameters):
        agi = person("adjusted_gross_income_person", period)
        p = parameters(period).gov.states["in"].tax.income
        # Since Indiana does not have a standard deduction, we apply the maximum
        # personal exemption amount
        personal_exemptions = p.exemptions.base.amount
        annuity = person("in_civil_service_annuity_deduction_person", period)
        social_security = person("taxable_social_security", period)
        military = person("in_military_retirement_deduction_person", period)
        base = agi - personal_exemptions
        # Restore only the filer's IRA deduction to the wage floor. Other
        # losses still limit it, and the taxable pension balance is unchanged.
        wages = person("irs_employment_income", period) - personal_exemptions
        filer = person("is_tax_unit_head_or_spouse", period)
        ira = person("traditional_ira_deduction", period) * filer
        wage_floor = min_(base + ira, wages)
        untaxed = annuity + social_security + military
        return p.agi_rate * max_(max_(base - untaxed, wage_floor), 0)
