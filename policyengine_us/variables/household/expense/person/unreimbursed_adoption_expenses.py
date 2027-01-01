from policyengine_us.model_api import *


class unreimbursed_adoption_expenses(Variable):
    value_type = float
    entity = Person
    label = "Unreimbursed adoption expenses"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Costs of adopting this person that the household paid itself, such as "
        "medical and hospital costs, counseling, legal fees and agency fees, "
        "in this year or an earlier year. Leave out costs that an employer, a "
        "public program or anyone else paid or reimbursed. Record the amount "
        "on the adopted person, in the year the adoption becomes final. "
        "qualified_adoption_assistance_expense holds the costs an employer "
        "pays through an adoption assistance program."
    )
    reference = (
        # Arizona: unreimbursed costs of adoption, paragraph 12
        "https://www.azleg.gov/ars/43/01022.htm",
        # Ohio, former R.C. 5747.37(B): expenses the taxpayer and spouse
        # incurred to adopt the child
        "https://codes.ohio.gov/assets/laws/revised-code/authenticated/57/5747/5747.37/9-29-2015/5747.37-9-29-2015.pdf#page=1",
    )
