from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    dependent_line_1e,
)


class ok_stc_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma gross household income for the sales tax credit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Gross household income for the Oklahoma sales tax credit (Form "
        "538-S): gross household income (ok_gross_income) less the deferred "
        "income of everyone in the household, which counts when it is "
        "distributed. The property tax credit has no such exclusion."
    )
    reference = (
        # 68 O.S. 5012 counts income "received".
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93283",
        # OAC 710:50-15-96(c): not "income that is considered deferred".
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=81",
        # 75 O.S. 308.2(C): rules "shall have the force of law".
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93515",
        # 2025 and 2026 Forms 538-S, total gross household income.
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/538-S-2025.pdf#page=3",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/538-S.pdf#page=3",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.credits.sales_tax
        income = tax_unit("ok_gross_income", period)
        # 68 O.S. 5012 counts income "received", and OAC 710:50-15-96(c)
        # leaves out "income that is considered deferred" until it is
        # distributed, when retirement_distributions counts it. Remove the
        # deferrals of every household member, as ok_gross_income counts
        # every member's income.
        person = tax_unit.members
        deferred = add(person, period, p.deferred_income_sources)
        # ok_gross_income counts the care benefits in box 10 of Form W-2. A
        # dependent's IRA deduction can also come out of taxable care benefits
        # that box 10 doesn't hold, such as last year's benefits used this
        # year (Form 2441 line 13). The household received those too.
        box_10 = max_(person("dependent_care_employer_benefits", period), 0)
        benefits_outside_box_10 = person("is_tax_unit_dependent", period) * max_(
            dependent_line_1e(person, period, parameters) - box_10, 0
        )
        household_deferred = person.household.sum(deferred - benefits_outside_box_10)
        return max_(0, income - tax_unit.value_from_first_person(household_deferred))
