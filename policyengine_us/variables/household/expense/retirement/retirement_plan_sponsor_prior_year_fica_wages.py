from policyengine_us.model_api import *


class retirement_plan_sponsor_prior_year_fica_wages(Variable):
    value_type = float
    entity = Person
    label = "Prior-year Social Security wages from the retirement plan sponsor"
    unit = USD
    definition_period = YEAR
    documentation = (
        "For the contribution year, enter Social Security wages paid by the plan "
        "sponsor in the preceding calendar year, including zero for a new "
        "sponsor that paid no wages. Defaults to the person's prior-year "
        "gross payroll tax wages as a proxy."
    )
    reference = "https://www.govinfo.gov/content/pkg/PLAW-117publ328/pdf/PLAW-117publ328.pdf#page=933"

    def formula(person, period, parameters):
        return person("payroll_tax_gross_wages", period.last_year)
