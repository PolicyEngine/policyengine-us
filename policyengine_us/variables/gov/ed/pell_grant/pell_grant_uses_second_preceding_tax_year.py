from policyengine_us.model_api import *


class pell_grant_uses_second_preceding_tax_year(Variable):
    entity = TaxUnit
    value_type = bool
    definition_period = YEAR
    default_value = False
    label = "Pell Grant uses the tax data entered for the second preceding tax year"
    documentation = (
        "Enter true for the award year (2024 for 2024-25) when the tax unit's "
        "income, ages, tax-unit roles and other tax inputs are also entered "
        "for the year two years before (2022). Once entered, it also applies to "
        "later years unless false is entered for them. The law uses that year's income "
        "and taxes (20 U.S.C. 1070a(a)(2)(A) and 1087vv(a)). False, the default, "
        "uses the award year's tax data in place of that year's. With true, "
        "an income entered for an earlier year but not for that one carries "
        "forward, and the model can index it. Anything entered for neither "
        "reads as its default: an "
        "income left out counts as zero and can give a maximum grant, and an "
        "age left out counts as 40, which can turn a student claimed by their "
        "parents into a filer. Family size and marital status stay those of "
        "the award year. Whether a parent was a head of household or a "
        "surviving spouse, or received the earned income tax credit, comes "
        "from the earlier year. For a child living with the student and claimed "
        "from another home, only the earlier year's age, full-time study and "
        "disability decide whether the child qualifies. If such a child's age "
        "is left out for that year, it is worked out from the award year's "
        "age. Even with a disability, the child must have been born by "
        "the end of the tax year. With false, a child claimed from another "
        "home must be at least two at the end of the award year, so enter 2 "
        "for 2026 if the child was born in 2024. False uses the award year's filing status "
        "as a proxy. At $30,000 a parent who was head of household in 2024 "
        "and single in 2026 can get $740 instead of $7,395. With true and "
        "both statuses entered the award is $7,395. "
        "Enter the amounts as they stand on the return, in "
        "whole dollars if the return is in whole dollars, or set "
        "pell_grant_return_filed_in_whole_dollars for that award year to "
        "round the return lines from cents. For complex self-employment, "
        "enter the return's adjusted_gross_income and each person's "
        "self_employment_tax: at the lowest award, one dollar decides between "
        "that award and nothing. "
        "pell_grant_dependent_income_tax_paid is an amount "
        "that the user enters for the award year; enter the tax of the right "
        "tax year. Awards before 2024-25 use the Expected Family Contribution "
        "and don't read this input. With true, the "
        "worksheet steps are in whole dollars, as in the Department of "
        "Education's guide, unless pell_grant_worksheet_in_whole_dollars is "
        "false."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1070a#a_2_A",
        "https://www.law.cornell.edu/uscode/text/20/1087vv#a",
    )
