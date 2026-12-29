from policyengine_us.model_api import *


class pa_unreimbursed_employee_business_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania unreimbursed employee business expenses"
    unit = USD
    documentation = (
        "Unreimbursed employee business expenses that Pennsylvania subtracts "
        "from the same person's compensation (PA-40 line 1b, Schedule UE). "
        "Pennsylvania allows 100% of them, without the federal percentage "
        "floor or suspension. They cannot exceed the person's compensation, "
        "and spouses may not use each other's. The limit applies to each "
        "employer's compensation, but wages are one amount per person here. "
        "Expenses that Pennsylvania disallows but federal law allowed, such "
        "as professional society dues, are not separated in the input."
    )
    definition_period = YEAR
    reference = (
        # 72 P.S. 7301(d)(v): compensation does not include "payments to
        # reimburse actual expenses". The Pennsylvania Supreme Court reads
        # this to exclude an employee's unreimbursed business expenses too.
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/1971/0/0002..PDF#page=112",
        # 61 Pa. Code 101.6(c)(5), and Ritz v. Commonwealth, 432 A.2d 169
        # (Pa. 1981), in its Notes of Decisions.
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/061/chapter101/s101.6.html",
        # PA PIT Guide, Gross Compensation: court rulings, the 100% rule, and
        # the limit to each employer's and taxpayer's compensation.
        # PDF pages 33-34, 36
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/papersonalincometaxguide/documents/pitguide_grosscompensation.pdf#page=33",
        # 2025 PA-40 Schedule UE and its instructions
        # PDF pages 1, 3-4
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40ue.pdf#page=1",
        # PA-40 IN, income not taxable for PA PIT purposes: dependent care
        # assistance to the extent excludable under IRC 129.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=8",
        "https://uscode.house.gov/us/usc/t26/s129/#b",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        expenses = person("unreimbursed_business_employee_expenses", period)
        # Federal wages leave out all dependent care benefits. The part
        # above the IRC 129 exclusion is taxable employer compensation,
        # reported separately in federal gross income. Federal wages here
        # still include Medicaid waiver pay, which Pennsylvania also taxes.
        # Other line 1a compensation, such as taxable early retirement
        # distributions, does not come from the employer the expenses are for.
        compensation = add(
            person,
            period,
            [
                "irs_employment_income",
                "pa_taxable_elective_deferrals",
                "taxable_dependent_care_benefits",
            ],
        )
        return min_(expenses, compensation)
